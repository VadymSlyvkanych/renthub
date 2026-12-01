#!/bin/bash
# Stop a RentHub server (needs a configured AWS CLI). Data on the disk is kept;
# a stopped instance costs only its disk (about $2/month for 20 GB).
#
#     deploy/aws-stop.sh renthub-vadym      # or: NAME=renthub-vadym deploy/aws-stop.sh
set -euo pipefail

NAME="${1:-${NAME:-renthub}}"

read -r ID STATE < <(aws ec2 describe-instances \
  --filters "Name=tag:Name,Values=$NAME" \
            "Name=instance-state-name,Values=pending,running,stopping,stopped" \
  --query 'Reservations[0].Instances[0].[InstanceId,State.Name]' --output text)
if [ "$ID" = "None" ]; then
  echo "no instance named $NAME" >&2
  exit 1
fi

if [ "$STATE" = "stopped" ]; then
  echo "instance $NAME ($ID) is already stopped"
  exit 0
fi
if [ "$STATE" = "pending" ]; then
  aws ec2 wait instance-running --instance-ids "$ID"
fi
aws ec2 stop-instances --instance-ids "$ID" >/dev/null
echo "stopping $NAME ($ID)..."
aws ec2 wait instance-stopped --instance-ids "$ID"
echo "stopped"
