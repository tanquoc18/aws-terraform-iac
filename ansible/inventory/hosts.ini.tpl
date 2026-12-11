[harbor]
harbor_server ansible_host=${harbor_public_ip} harbor_private_ip=${harbor_private_ip} harbor_volume_id=${harbor_data_volume_id} ansible_user=ubuntu

[k3s_server]
k3s_master ansible_host=${k3s_server_public_ip} server_private_ip=${k3s_server_private_ip} ansible_user=ubuntu

[k3s_worker]
k3s_node1 ansible_host=${k3s_worker_private_ip} worker_private_ip=${k3s_worker_private_ip} ansible_user=ubuntu ansible_ssh_common_args='-o ProxyJump=ubuntu@${k3s_server_public_ip} -o StrictHostKeyChecking=accept-new'

[k3s_cluster:children]
k3s_server
k3s_worker

[all:vars]
ansible_python_interpreter=/usr/bin/python3
ansible_ssh_private_key_file=~/.ssh/vockey.pem
ansible_ssh_common_args='-o StrictHostKeyChecking=accept-new'
harbor_hostname=hub.${harbor_public_ip}.nip.io
harbor_public_ip=${harbor_public_ip}
harbor_private_ip=${harbor_private_ip}
harbor_volume_id=${harbor_data_volume_id}
k3s_server_public_ip=${k3s_server_public_ip}
k3s_server_private_ip=${k3s_server_private_ip}
k3s_worker_private_ip=${k3s_worker_private_ip}
k3s_version=v1.35.10+k3s1
rds_endpoint=${rds_endpoint}
