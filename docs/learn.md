# FinOps learning guide

## Read the cost report

Cost Explorer UnblendedCost provides monthly AWS billing amounts in the returned currency. Estimated amounts can change, and credits/refunds may be negative. Compare completed months in the same currency. Account-level service charges are different from resource-level savings.

## Understand cross-account STS

Your customer role trust allows the exact platform principal and a generated external ID. STS creates temporary session credentials with a limited duration. A role policy controls permitted actions and organization policy can further restrict them. CloudOptix uses target account credentials only for inventory and billing and never requests visitor keys.

## CLI examples for your own approved profile

The following read-only commands are learning examples. Run them only with an approved account and region, after reviewing API charges.

```sh
aws sts get-caller-identity --profile YOUR_PROFILE
aws ec2 describe-volumes --region us-east-1 --profile YOUR_PROFILE
aws ec2 describe-addresses --region us-east-1 --profile YOUR_PROFILE
aws cloudwatch list-metrics --namespace AWS/EC2 --metric-name CPUUtilization --profile YOUR_PROFILE --region us-east-1
```

The last command requires your own appropriate permission; CloudOptix requests metric statistics directly.

## Manual AWS alerts

In AWS Billing and Cost Management, open Budgets and choose Create budget. Choose a cost budget, specify the period and amount, configure actual or forecast notification thresholds and confirm recipient ownership. Review notification and budget pricing. In Cost Anomaly Detection, configure a monitor appropriate for your account and select an alert subscription and threshold. Review actual observed impacts and investigate root causes. Alerts do not impose caps.

## Review findings

Check resource owner, dependencies, recovery policy, change process, and business impact. An unattached volume may be kept deliberately; EIPs may be reserved for failover; snapshots may support AMIs; low CPU may mask other bottlenecks. Use your normal authorized change process and remove the role stack when CloudOptix access is no longer needed.

