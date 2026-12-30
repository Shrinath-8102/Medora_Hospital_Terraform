# Cloud Store

A small e-commerce style web app that I deployed on AWS using Terraform.
I built this project to learn how a real production setup works, not just
how to launch a single EC2 instance.

The site runs behind a load balancer, the servers are in private subnets,
and the database is not exposed to the internet at all.

## Architecture

```
                Internet
                    |
             Application Load Balancer
                    |
        +-----------+-----------+
        |                       |
   EC2 (private)           EC2 (private)
        |                       |
        +-----------+-----------+
                    |
              RDS Database
              (private subnet)
```

Everything is created with Terraform. The Terraform state is stored in S3
so I don't lose it if I change my laptop.

## Tech Stack

- AWS: ALB, EC2, Auto Scaling, RDS, VPC, CloudWatch, SNS
- Terraform for infrastructure
- GitHub Actions for deployment
- Prometheus and Grafana for monitoring

## How Deployment Works

I don't deploy manually anymore. Whenever I push code to GitHub,
GitHub Actions runs Terraform and applies the changes automatically.

```
git push -> GitHub Actions -> Terraform -> AWS
```

## Monitoring and Alerts

I set up CloudWatch alarms for the things that actually matter:

- CPU usage goes above 70%
- The site starts returning 5xx errors
- A server becomes unhealthy

If any of these happen, I get an email alert through SNS.
I also made a CloudWatch dashboard for CPU, requests, errors and
database CPU, and a Grafana dashboard for live server metrics.

## Load Testing

I tested the site from my laptop using curl with 100 parallel connections.
It handled around 144 requests per second and kept returning 200.

```powershell
curl.exe -Z --parallel-max 100 -s <url>
```

## What I Learned

- Why servers should be in private subnets and only the load balancer
  should be public
- How Auto Scaling replaces an unhealthy server on its own
- Why Terraform state should be stored remotely in S3
- How to set up alerts so I find out about a problem before users do
- That latency is real. My server is in us-east-1, so a single request
  from India takes around 0.7 seconds even when the server is fast

## Future Improvements

- Add HTTPS with a proper domain name
- Move the app into Docker
- Add a CDN in front of the load balancer

## Note

This project runs on real AWS resources, so I destroy it when I am not
using it to avoid unnecessary billing.

```bash
terraform destroy
```


**Screenshots**

<img width="1600" height="899" alt="Home" src="https://github.com/user-attachments/assets/24f1f8cb-38ae-42ed-98bb-29dade1cfaf1" />





<img width="1600" height="899" alt="Logged_user" src="https://github.com/user-attachments/assets/212eeabd-6e27-4493-b4b5-d764c356bad0" />


<img width="1600" height="899" alt="Cloudwatch" src="https://github.com/user-attachments/assets/b944a46d-ea59-4286-b7ee-59910b14a13f" />


<img width="1600" height="899" alt="Prometheus" src="https://github.com/user-attachments/assets/0f3b093c-e42e-456f-a7ee-11cffb1518c6" />


<img width="1600" height="899" alt="Grafana" src="https://github.com/user-attachments/assets/0c52c4e5-e706-4964-9f69-7e14115e2fe0" />


<img width="1600" height="899" alt="Github_Actions" src="https://github.com/user-attachments/assets/19f53974-5917-420a-928b-e59b58fd3430" />






