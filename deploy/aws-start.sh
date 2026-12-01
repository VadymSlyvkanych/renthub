#!/bin/bash
# Start a stopped RentHub server and print its address (needs a configured AWS CLI).
#
#     deploy/aws-start.sh renthub-vadym      # or: NAME=renthub-vadym deploy/aws-start.sh
#
# After a stop/start the instance gets a new public IP; the server updates
# the site address by itself on boot (deploy/update-address.sh), this script
# only waits until the site answers over HTTPS.
set -euo pipefail

NAME="${1:-${NAME:-renthub}}"

find_instance() {
  aws ec2 describe-instances \
    --filters "Name=tag:Name,Values=$NAME" \
              "Name=instance-state-name,Values=pending,running,stopping,stopped" \
    --query 'Reservations[0].Instances[0].[InstanceId,State.Name]' --output text
}

read -r ID STATE < <(find_instance)
if [ "$ID" = "None" ]; then
  echo "no instance named $NAME" >&2
  exit 1
fi
echo "instance $NAME ($ID) is $STATE"

if [ "$STATE" = "stopping" ]; then
  echo "waiting until it stops..."
  aws ec2 wait instance-stopped --instance-ids "$ID"
  STATE=stopped
fi
if [ "$STATE" = "stopped" ]; then
  aws ec2 start-instances --instance-ids "$ID" >/dev/null
  echo "starting..."
fi
aws ec2 wait instance-running --instance-ids "$ID"

IP=$(aws ec2 describe-instances --instance-ids "$ID" \
  --query 'Reservations[0].Instances[0].PublicIpAddress' --output text)
URL="https://${IP//./-}.sslip.io/"
echo "running, IP $IP; waiting for the site (usually 1-3 minutes)..."

for _ in $(seq 60); do
  if curl -sf -o /dev/null --max-time 5 "$URL"; then
    echo
    echo "Site:  $URL"
    echo "API:   ${URL}api/docs/"
    echo "Admin: ${URL}admin/"
    exit 0
  fi
  sleep 5
done

echo "the site does not answer yet: $URL" >&2
echo "check: ssh -i ~/.ssh/<key>.pem ubuntu@$IP 'sudo journalctl -u renthub'" >&2
exit 1
