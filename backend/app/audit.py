from datetime import datetime, timedelta, timezone
from decimal import Decimal
from time import monotonic

from fastapi import HTTPException
from .aws import AWS_ERRORS


class Audit:
    def __init__(self, store, session, target, account):
        self.store, self.session, self.target, self.account = store, session, target, account
        self.deadline = monotonic() + 90
        self.attempts = 0
        self.calls = 0
        self.warnings = []
        self.now = datetime.now(timezone.utc)
        self.findings = []
        self.inventory = []

    def call(self, service, region, operation, **kwargs):
        self.store.check(self.session)
        if monotonic() >= self.deadline or self.calls >= 100:
            raise HTTPException(429, "Audit request or time limit reached.")
        client = self.target.client(service, region)
        with self.store.lock:
            self.store.check(self.session)
            if service == "ce":
                self.store.reserve_ce(self.account, self.attempts)
                self.attempts += 1
            self.calls += 1
        response = getattr(client, operation)(**kwargs)
        self.store.check(self.session)
        return response

    def pages(self, service, region, operation, key, token="NextToken", output_token=None, **kwargs):
        items = []
        next_token = None
        complete = True
        try:
            for _ in range(3):
                args = dict(kwargs)
                if next_token:
                    args[token] = next_token
                response = self.call(service, region, operation, **args)
                items.extend(response.get(key, []))
                next_token = response.get(output_token or token)
                if len(items) > 300:
                    items, complete = items[:300], False
                    break
                if not next_token:
                    break
            else:
                complete = False
        except AWS_ERRORS:
            complete = False
        except HTTPException as exc:
            if exc.status_code == 401:
                raise
            complete = False
        if not complete:
            self.warnings.append(f"{region}: {operation} incomplete or unavailable.")
        return items, complete

    def cost(self, dimension, months):
        start_index = self.now.year * 12 + self.now.month - months
        start = f"{start_index // 12:04}-{start_index % 12 + 1:02}-01"
        end = self.now.date().isoformat()
        periods, complete = self.pages(
            "ce", "us-east-1", "get_cost_and_usage", "ResultsByTime",
            token="NextPageToken", TimePeriod={"Start": start, "End": end},
            Granularity="MONTHLY", Metrics=["UnblendedCost"],
            GroupBy=[{"Type": "DIMENSION", "Key": dimension}],
        )
        values = {}
        for period in periods:
            date = period["TimePeriod"]["Start"]
            row = values.setdefault(date, {"start": date, "end": period["TimePeriod"]["End"],
                                           "estimated": False, "groups": {}})
            row["estimated"] |= period.get("Estimated", False)
            for group in period.get("Groups", []):
                metric = group.get("Metrics", {}).get("UnblendedCost")
                if not metric:
                    complete = False
                    continue
                key = (group["Keys"][0], metric["Unit"])
                row["groups"][key] = row["groups"].get(key, Decimal(0)) + Decimal(metric["Amount"])
        result = []
        for date in sorted(values):
            row = values[date]
            groups = [{"name": name, "currency": currency, "amount": str(amount)}
                      for (name, currency), amount in sorted(row["groups"].items())]
            totals = {}
            for group in groups:
                unit = group["currency"]
                totals[unit] = totals.get(unit, Decimal(0)) + Decimal(group["amount"])
            result.append({"start": date, "end": row["end"], "estimated": row["estimated"],
                           "groups": groups, "totals": {unit: str(amount) for unit, amount in totals.items()}})
        return {"start": start, "end": end, "metric": "UnblendedCost",
                "complete": complete, "periods": result}

    def finding(self, kind, region, resource, state, evidence, review):
        if len(self.findings) >= 1000:
            if "Finding limit reached." not in self.warnings:
                self.warnings.append("Finding limit reached.")
            return
        self.findings.append(dict(kind=kind, region=region, resource=resource, state=state,
                                  evidence=evidence, observed=self.now.isoformat(),
                                  review=review, savings="Not estimated"))

    def count(self, region, kind, items, complete):
        self.inventory.append(dict(region=region, kind=kind, count=len(items) if complete or items else None,
                                   complete=complete))

    def scan_region(self, region, snapshot_days, cpu_threshold):
        volumes, complete = self.pages("ec2", region, "describe_volumes", "Volumes", MaxResults=100)
        self.count(region, "EBS volumes", volumes, complete)
        for v in volumes:
            if v["State"] == "available" and not v.get("Attachments"):
                self.finding("Unattached EBS", region, v["VolumeId"], "available",
                             f"{v['Size']} GiB; no attachments at observation.",
                             "Confirm workload ownership and backup/retention requirements before any action.")

        addresses, complete = self.pages("ec2", region, "describe_addresses", "Addresses")
        self.count(region, "Elastic IPs", addresses, complete)
        for a in addresses:
            if a.get("AllocationId") and not any(a.get(k) for k in ("AssociationId", "InstanceId", "NetworkInterfaceId")):
                self.finding("Unassociated Elastic IP", region, a["AllocationId"], "unassociated",
                             "Allocated address with no observed association.",
                             "Check reserved addresses, DNS and failover plans.")

        snapshots, complete = self.pages("ec2", region, "describe_snapshots", "Snapshots",
                                         OwnerIds=["self"], MaxResults=100)
        self.count(region, "Owned snapshots", snapshots, complete)
        for s in snapshots:
            age = (self.now - s["StartTime"]).days
            if s.get("OwnerId") == self.account and age >= snapshot_days:
                self.finding("Old snapshot", region, s["SnapshotId"], s["State"],
                             f"Creation age {age} days (threshold {snapshot_days}).",
                             "Review retention, recovery, sharing and AMI dependencies.")

        reservations, complete = self.pages("ec2", region, "describe_instances", "Reservations", MaxResults=100)
        instances = [i for r in reservations for i in r["Instances"]]
        if len(instances) > 300:
            instances, complete = instances[:300], False
            self.warnings.append(f"{region}: EC2 instance inventory limited to 300.")
        self.count(region, "EC2 instances", instances, complete)
        running = [i for i in instances if i["State"]["Name"] == "running"]
        if len(running) > 20:
            self.warnings.append(f"{region}: CPU checks limited to 20 running instances.")
        end = self.now.replace(minute=0, second=0, microsecond=0)
        start = end - timedelta(days=7)
        for i in running[:20]:
            instance = i["InstanceId"]
            try:
                response = self.call("cloudwatch", region, "get_metric_statistics",
                                     Namespace="AWS/EC2", MetricName="CPUUtilization",
                                     Dimensions=[{"Name": "InstanceId", "Value": instance}],
                                     StartTime=start, EndTime=end, Period=3600, Statistics=["Average"])
                points = {p["Timestamp"]: Decimal(str(p["Average"])) for p in response.get("Datapoints", [])
                          if start <= p["Timestamp"] < end and p["Timestamp"].minute == 0
                          and p["Timestamp"].second == 0}
                if len(points) < 152 or len(points) > 168 or any(not p.is_finite() or p < 0 or p > 100 for p in points.values()):
                    self.warnings.append(f"{region}: CPU history insufficient for {instance}.")
                    continue
                mean = sum(points.values(), Decimal(0)) / len(points)
                if mean < Decimal(str(cpu_threshold)):
                    self.finding("Low CPU EC2", region, instance, "running",
                                 f"7-day hourly average {mean:.2f}% from {len(points)}/168 hours; threshold {cpu_threshold}%.",
                                 "Review memory, network, workload cycles and business criticality before rightsizing.")
            except AWS_ERRORS:
                self.warnings.append(f"{region}: CPU metrics unavailable for {instance}.")
            except HTTPException as exc:
                if exc.status_code == 401:
                    raise
                self.warnings.append(f"{region}: CPU checks limited.")
                break

    def extra_inventory(self, region):
        # Count metadata only; function configuration and object contents are excluded.
        specs = [
            ("ec2", "describe_nat_gateways", "NatGateways", "NAT gateways", "NextToken", "NextToken", {"MaxResults": 100}),
            ("elbv2", "describe_load_balancers", "LoadBalancers", "Load balancers (v2)", "Marker", "NextMarker", {"PageSize": 100}),
            ("rds", "describe_db_instances", "DBInstances", "RDS instances", "Marker", "Marker", {"MaxRecords": 100}),
            ("dynamodb", "list_tables", "TableNames", "DynamoDB tables", "ExclusiveStartTableName", "LastEvaluatedTableName", {"Limit": 100}),
            ("ecs", "list_clusters", "clusterArns", "ECS clusters", "nextToken", "nextToken", {"maxResults": 100}),
            ("eks", "list_clusters", "clusters", "EKS clusters", "nextToken", "nextToken", {"maxResults": 100}),
            ("sns", "list_topics", "Topics", "SNS topics", "NextToken", "NextToken", {}),
            ("sqs", "list_queues", "QueueUrls", "SQS queues", "NextToken", "NextToken", {"MaxResults": 100}),
        ]
        for service, op, key, label, token, output, params in specs:
            items, complete = self.pages(service, region, op, key, token, output, **params)
            self.count(region, label, items, complete)

    def governance(self):
        budgets, complete = self.pages("budgets", "us-east-1", "describe_budgets", "Budgets",
                                       AccountId=self.account, MaxResults=100)
        values = [{"name": b["BudgetName"], "type": b["BudgetType"], "time_unit": b["TimeUnit"],
                   "limit": b.get("BudgetLimit"), "actual": b.get("CalculatedSpend", {}).get("ActualSpend")}
                  for b in budgets]
        anomalies, anomaly_complete = self.pages(
            "ce", "us-east-1", "get_anomalies", "Anomalies", MaxResults=100,
            DateInterval={"StartDate": (self.now.date() - timedelta(days=30)).isoformat(),
                          "EndDate": self.now.date().isoformat()})
        return {"budgets": values, "budgets_complete": complete,
                "anomalies": [{"id": a["AnomalyId"], "start": a.get("AnomalyStartDate"),
                               "end": a.get("AnomalyEndDate"), "impact": a.get("Impact", {}).get("TotalImpact")}
                              for a in anomalies], "anomalies_complete": anomaly_complete}

    def run(self, options):
        cost = self.cost("SERVICE", options.months)
        region_cost = self.cost("REGION", options.months)
        for region in options.regions:
            self.scan_region(region, options.snapshot_days, options.cpu_threshold)
        governance = None
        if options.extensions:
            governance = self.governance()
            for region in options.regions:
                self.extra_inventory(region)
            buckets, complete = self.pages("s3", "us-east-1", "list_buckets", "Buckets",
                                           "ContinuationToken", MaxBuckets=100)
            self.count("Account", "S3 buckets", buckets, complete)
        return {"observed": self.now.isoformat(),
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "criteria": options.model_dump(exclude={"consent"}), "regions": options.regions, "cost": cost,
                "region_cost": region_cost, "findings": self.findings, "inventory": self.inventory,
                "governance": governance, "warnings": self.warnings, "ce_attempts": self.attempts,
                "aws_attempts": self.calls}


