ls -la /etc/nginx/sites-available
total 32
drwxr-xr-x 2 root root 4096 Dec 14 05:12 .
drwxr-xr-x 8 root root 4096 Sep 14 14:00 ..
-rw-r--r-- 1 root root 1437 Sep 14 17:12 chatbot.susanadeoro.com
-rw-r--r-- 1 root root 2412 May 30  2023 default
-rw-r--r-- 1 root root 1718 Dec 14 05:12 iris.lab406.com

chatbot.susanadeoro.com era el dominio que usaba anteriormente pero el definitivo es iris.lab406.com

=================================================

cat /etc/nginx/sites-available/iris.lab406.com
# Redirigir HTTP a HTTPS
server {
    listen 80;
    server_name iris.lab406.com;
    return 301 https://$server_name$request_uri;
}

# Servidor HTTPS principal
server {
    listen 443 ssl http2;
    server_name iris.lab406.com;

    # Cloudflare Origin Certificate
    ssl_certificate /etc/ssl/cloudflare/cert.pem;
    ssl_certificate_key /etc/ssl/cloudflare/key.pem;

    # SSL config
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;

    # Logs
    access_log /var/log/nginx/iris-lab406-access.log;
    error_log /var/log/nginx/iris-lab406-error.log;

    client_max_body_size 50M;

    # Bloqueo Temporal para /docs
    location ~ ^/(docs|redoc|openapi.json) {
        return 404;
    }

    # Proxy a FastAPI
    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        
        proxy_read_timeout 300s;
        proxy_connect_timeout 75s;
        
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }

    # OAuth callback (CRÍTICO)
    location /api/v1/auth/ {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        proxy_redirect off;
    }

    # Health check
    location /health {
        proxy_pass http://localhost:8000/health;
        access_log off;
    }
}

==============================================================

ls -la /etc/ssl
total 56
drwxr-xr-x  5 root root  4096 Dec  4 04:33 .
drwxr-xr-x 96 root root  4096 Dec 13 06:17 ..
drwxr-xr-x  2 root root 20480 Sep 14 16:57 certs
drwxr-xr-x  2 root root  4096 Dec  4 05:02 cloudflare
-rw-r--r--  1 root root 12419 Feb  5  2025 openssl.cnf
drwx------  2 root root  4096 Dec  4 05:00 private
root@srv987214:/# ls -la /etc/ssl/cloudflare
total 24
drwxr-xr-x 2 root root 4096 Dec  4 05:02 .
drwxr-xr-x 5 root root 4096 Dec  4 04:33 ..
-rw-r--r-- 1 root root 1664 Dec  4 05:01 cert.pem
-rw------- 1 root root 1700 Dec  4 05:02 key.pem

==================================================================

sudo ufw status numbered
Status: active

     To                         Action      From
     --                         ------      ----
[ 1] 22/tcp                     ALLOW IN    Anywhere                  
[ 2] 8000                       ALLOW IN    Anywhere                  
[ 3] 80                         ALLOW IN    Anywhere                  
[ 4] 443                        ALLOW IN    Anywhere                  
[ 5] 22/tcp (v6)                ALLOW IN    Anywhere (v6)             
[ 6] 8000 (v6)                  ALLOW IN    Anywhere (v6)             
[ 7] 80 (v6)                    ALLOW IN    Anywhere (v6)             
[ 8] 443 (v6)                   ALLOW IN    Anywhere (v6) 

=================================================================

cd /opt/telegram_saas/telegram_saas_platform/
root@srv987214:/opt/telegram_saas/telegram_saas_platform# docker network ls
NETWORK ID     NAME                             DRIVER    SCOPE
d7f8243263be   bridge                           bridge    local
f92a183dca72   host                             host      local
afcd64b7fcf0   none                             null      local
7fe0e1e9a2a1   telegram_saas_platform_default   bridge    local