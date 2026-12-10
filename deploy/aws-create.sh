#!/bin/bash
# Create a RentHub server on AWS EC2 from your computer (needs a configured AWS CLI).
#
#     KEY_NAME=key-Vadym deploy/aws-create.sh
#     NAME=renthub-test KEY_NAME=key-Vadym deploy/aws-create.sh   # another name
#
# Creates a security group (SSH from your current IP only, HTTP/HTTPS for everyone)
# and an Ubuntu 24.04 instance that runs deploy/server-setup.sh on first boot.
# The site is ready about 5-7 minutes later.
set -euo pipefail
cd "$(dirname "$0")/.."

NAME="${NAME:-renthub}"
KEY_NAME="${KEY_NAME:?set KEY_NAME to your EC2 key pair name, e.g. KEY_NAME=key-Vadym}"
INSTANCE_TYPE="${INSTANCE_TYPE:-t3.micro}"
SG_NAME="$NAME-sg"

MY_IP=$(curl -s https://checkip.amazonaws.com | tr -d '[:space:]')
VPC=$(aws ec2 describe-vpcs --filters Name=isDefault,Values=true --query 'Vpcs[0].VpcId' --output text)

# Security group (reused if it already exists)
SG=$(aws ec2 describe-security-groups --filters "Name=group-name,Values=$SG_NAME" \
  --query 'SecurityGroups[0].GroupId' --output text)
if [ "$SG" = "None" ]; then
  SG=$(aws ec2 create-security-group --group-name "$SG_NAME" --vpc-id "$VPC" \
    --description "RentHub: SSH from owner IP, HTTP/HTTPS public" \
    --tag-specifications "ResourceType=security-group,Tags=[{Key=Name,Value=$SG_NAME},{Key=Project,Value=renthub},{Key=Owner,Value=$KEY_NAME}]" \
    --query GroupId --output text)
  aws ec2 authorize-security-group-ingress --group-id "$SG" --ip-permissions \
    "IpProtocol=tcp,FromPort=22,ToPort=22,IpRanges=[{CidrIp=$MY_IP/32,Description=SSH-owner}]" \
    "IpProtocol=tcp,FromPort=80,ToPort=80,IpRanges=[{CidrIp=0.0.0.0/0,Description=HTTP}]" \
    "IpProtocol=tcp,FromPort=443,ToPort=443,IpRanges=[{CidrIp=0.0.0.0/0,Description=HTTPS}]" >/dev/null
  echo "security group $SG_NAME created ($SG), SSH allowed from $MY_IP"
else
  echo "security group $SG_NAME exists ($SG)"
fi

# Latest official Ubuntu 24.04 image (Canonical)
AMI=$(aws ec2 describe-images --owners 099720109477 \
  --filters 'Name=name,Values=ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*' \
  --query 'sort_by(Images,&CreationDate)[-1].ImageId' --output text)

ID=$(aws ec2 run-instances --image-id "$AMI" --instance-type "$INSTANCE_TYPE" \
  --key-name "$KEY_NAME" --security-group-ids "$SG" \
  --block-device-mappings 'DeviceName=/dev/sda1,Ebs={VolumeSize=20,VolumeType=gp3,DeleteOnTermination=true}' \
  --user-data file://deploy/server-setup.sh \
  --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=$NAME},{Key=Project,Value=renthub},{Key=Owner,Value=$KEY_NAME}]" \
  --query 'Instances[0].InstanceId' --output text)
echo "instance $ID launched, waiting until it runs..."
aws ec2 wait instance-running --instance-ids "$ID"
IP=$(aws ec2 describe-instances --instance-ids "$ID" \
  --query 'Reservations[0].Instances[0].PublicIpAddress' --output text)

cat <<EOF

Server:  $NAME ($ID), IP $IP
Site:    https://${IP//./-}.sslip.io/   (ready in about 5-7 minutes)
Watch:   ssh -i ~/.ssh/$KEY_NAME.pem ubuntu@$IP 'sudo tail -f /var/log/renthub-setup.log'
Admin:   ssh -i ~/.ssh/$KEY_NAME.pem ubuntu@$IP 'sudo cat /root/renthub-admin-credentials.txt'
EOF
