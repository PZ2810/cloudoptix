# AWS identity and permissions

The customer role path is exactly `/cloudoptix/CloudOptixReadOnly` in the commercial AWS partition. Its trust specifies the approved platform role ARN and exact per-session ExternalId. The target ARN must match an account in the configured pilot allowlist. The server verifies the platform STS role name/account and the target STS account/name. After STS verification, the adapter reads only the exact customer role with iam:GetRole and rejects any trust policy that differs from the generated single statement. Operator review of the pilot stack remains required.

## Platform principal

Use an approved restricted AWS IAM role with **only** `sts:AssumeRole` on the precise pilot account role(s), for example `arn:aws:iam::123456789012:role/cloudoptix/CloudOptixReadOnly`. The application does not create this policy. STS GetCallerIdentity is used for verification (AWS does not require an explicit permission).

For the initial supervised pilot the operator provides an explicit path to a temporary credentials file outside the project, a named profile in that file, an accurate UTC expiration time and the exact principal ARN. The profile must include a session token, access key ID and secret key. These are operator-managed temporary role credentials; no visitor credential input. The adapter reads the specified profile directly and constructs SDK sessions with explicit credentials. There is no provider chain fallback. Expiration is checked locally and by AWS during verification. A supported independently approved workload identity can be added later.

## Customer role policy

The template contains only exact listed actions; `Resource: '*'` is needed for account-wide/list queries without required specific resource identifiers. Budgets and anomaly monitor reads are scoped to resources in the customer account. Billing calls use the primary billing view (no custom billing view ARN supplied). AWS may deny billing access because of billing settings, organization policies or missing configured monitors.

| Purpose | IAM actions | Authorization reference |
| --- | --- | --- |
| Discovery and core inventory | ec2:DescribeRegions, DescribeVolumes, DescribeAddresses, DescribeSnapshots, DescribeInstances, DescribeNatGateways | [EC2](https://docs.aws.amazon.com/service-authorization/latest/reference/list_ec2.html) |
| Verify customer trust | iam:GetRole scoped to the exact role ARN | [IAM](https://docs.aws.amazon.com/service-authorization/latest/reference/list_iam.html) |
| CPU statistics | cloudwatch:GetMetricStatistics | [CloudWatch](https://docs.aws.amazon.com/service-authorization/latest/reference/list_cloudwatch.html) |
| Billing and anomalies | ce:GetCostAndUsage, ce:GetAnomalies | [Cost Explorer](https://docs.aws.amazon.com/service-authorization/latest/reference/list_ce.html) |
| Existing budgets | budgets:ViewBudget (for DescribeBudgets) | [Budgets](https://docs.aws.amazon.com/service-authorization/latest/reference/list_budgets.html) |
| Load balancers | elasticloadbalancing:DescribeLoadBalancers | [ELBv2](https://docs.aws.amazon.com/service-authorization/latest/reference/list_elb-v2.html) |
| RDS | rds:DescribeDBInstances | [RDS](https://docs.aws.amazon.com/service-authorization/latest/reference/list_rds.html) |
| Tables | dynamodb:ListTables | [DynamoDB](https://docs.aws.amazon.com/service-authorization/latest/reference/list_dynamodb.html) |
| Clusters | ecs:ListClusters, eks:ListClusters | [ECS](https://docs.aws.amazon.com/service-authorization/latest/reference/list_ecs.html), [EKS](https://docs.aws.amazon.com/service-authorization/latest/reference/list_eks.html) |
| Topics and queues | sns:ListTopics, sqs:ListQueues | [SNS](https://docs.aws.amazon.com/service-authorization/latest/reference/list_sns.html), [SQS](https://docs.aws.amazon.com/service-authorization/latest/reference/list_sqs.html) |
| Buckets | s3:ListAllMyBuckets | [S3](https://docs.aws.amazon.com/service-authorization/latest/reference/list_s3.html) |

The official authorization references establish action names and supported resource types. The template has not been launched, and organization-specific authorization, cost data visibility and runtime behavior need separately approved verification.

## Evidence boundaries

Cost Explorer account/group amounts are actual reported UnblendedCost and AWS Estimated flags, not per-resource prices. Monthly billing data may be delayed, include refunds or contain negative amounts. A missing month or denied query is unknown. Old snapshots may be required by retention, AMIs and recovery. Low CPU uses a seven-day mean with at least 90% hourly coverage and is only a CPU signal. EIP/EBS findings report observed association/attachment state and do not infer time unattached.

