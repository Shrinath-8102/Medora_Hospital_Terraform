# monitoring server security
resource "aws_security_group" "monitoring" {
  name   = "monitoring-sg"
  vpc_id = aws_vpc.main.id
  ingress {
    from_port   = 3000
    to_port     = 3000
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  ingress {
    from_port   = 9090
    to_port     = 9090
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

# prometheus la server shodhaychi permission
resource "aws_iam_role" "monitoring" {
  name = "cloud-store-monitoring-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "monitoring" {
  name = "cloud-store-monitoring-policy"
  role = aws_iam_role.monitoring.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["ec2:DescribeInstances"]
      Resource = "*"
    }]
  })
}

resource "aws_iam_instance_profile" "monitoring" {
  name = "cloud-store-monitoring-profile"
  role = aws_iam_role.monitoring.name
}

# prometheus + grafana server
resource "aws_instance" "monitoring" {
  ami                    = data.aws_ami.amazon_linux.id
  instance_type          = "t3.micro"
  subnet_id              = aws_subnet.public[0].id
  vpc_security_group_ids = [aws_security_group.monitoring.id]
  iam_instance_profile   = aws_iam_instance_profile.monitoring.name
  tags = { Name = "cloud-store-monitoring" }

  user_data = <<-EOF
    #!/bin/bash
    dnf install -y docker
    systemctl enable --now docker
    mkdir -p /opt/monitoring
    cat > /opt/monitoring/prometheus.yml <<'PROM'
    global:
      scrape_interval: 15s
    scrape_configs:
      - job_name: app-servers
        ec2_sd_configs:
          - region: us-east-1
            port: 9100
        relabel_configs:
          - source_labels: [__meta_ec2_tag_Name]
            regex: cloud-store-app
            action: keep
    PROM
    docker run -d --name prometheus --restart unless-stopped -p 9090:9090 -v /opt/monitoring/prometheus.yml:/etc/prometheus/prometheus.yml prom/prometheus
    docker run -d --name grafana --restart unless-stopped -p 3000:3000 -e GF_SECURITY_ADMIN_PASSWORD=admin123 grafana/grafana
  EOF
}

output "grafana_url" {
  value = "http://${aws_instance.monitoring.public_ip}:3000"
}

output "prometheus_url" {
  value = "http://${aws_instance.monitoring.public_ip}:9090"
}