# Auditoria de Seguridad Rapida

## Ultimos logins exitosos
sudo last -20 | head -20
root     pts/0        169.254.0.1      Wed Dec 24 06:34   still logged in
root     pts/0        169.254.0.1      Wed Dec 24 06:33 - 06:34  (00:00)
root     pts/0        169.254.0.1      Wed Dec 24 06:01 - 06:33  (00:31)
root     pts/0        169.254.0.1      Wed Dec 24 05:30 - 05:47  (00:17)
root     pts/0        169.254.0.1      Sun Dec 14 05:06 - 05:19  (00:13)
root     pts/0        169.254.0.1      Sun Dec 14 04:31 - 04:36  (00:05)
root     pts/0        169.254.0.1      Sat Dec 13 20:38 - 20:42  (00:04)
root     pts/0        169.254.0.1      Sat Dec 13 19:14 - 19:53  (00:39)
root     pts/0        169.254.0.1      Sat Dec 13 18:05 - 18:16  (00:11)
root     pts/0        169.254.0.1      Sat Dec 13 17:46 - 18:03  (00:17)
root     pts/0        169.254.0.1      Sat Dec 13 07:54 - 07:59  (00:04)
root     pts/0        169.254.0.1      Wed Dec 10 19:12 - 19:31  (00:19)
root     pts/0        169.254.0.1      Wed Dec 10 18:55 - 19:09  (00:14)
root     pts/0        169.254.0.1      Wed Dec 10 17:25 - 18:06  (00:41)
root     pts/0        169.254.0.1      Wed Dec 10 17:09 - 17:21  (00:12)
root     pts/0        169.254.0.1      Wed Dec 10 16:47 - 17:06  (00:19)
root     pts/0        169.254.0.1      Tue Dec  9 03:52 - 04:14  (00:22)
root     pts/0        45.87.214.77     Thu Dec  4 04:33 - 08:03  (03:30)
root     pts/1        45.87.214.77     Thu Dec  4 03:23 - 04:20  (00:56)
root     pts/0        169.254.0.1      Thu Dec  4 03:03 - 03:25  (00:22)

## Intentos de login fallidos
sudo lastb -20 | head -20
user     ssh:notty    178.62.198.209   Wed Dec 24 06:36 - 06:36  (00:00)
user     ssh:notty    178.62.198.209   Wed Dec 24 06:36 - 06:36  (00:00)
user     ssh:notty    178.62.198.209   Wed Dec 24 06:36 - 06:36  (00:00)
user     ssh:notty    178.62.198.209   Wed Dec 24 06:36 - 06:36  (00:00)
test     ssh:notty    178.62.198.209   Wed Dec 24 06:35 - 06:35  (00:00)
test     ssh:notty    178.62.198.209   Wed Dec 24 06:35 - 06:35  (00:00)
test     ssh:notty    178.62.198.209   Wed Dec 24 06:34 - 06:34  (00:00)
test     ssh:notty    178.62.198.209   Wed Dec 24 06:34 - 06:34  (00:00)
test     ssh:notty    178.62.198.209   Wed Dec 24 06:34 - 06:34  (00:00)
test     ssh:notty    178.62.198.209   Wed Dec 24 06:34 - 06:34  (00:00)
test     ssh:notty    178.62.198.209   Wed Dec 24 06:33 - 06:33  (00:00)
test     ssh:notty    178.62.198.209   Wed Dec 24 06:33 - 06:33  (00:00)
test     ssh:notty    178.62.198.209   Wed Dec 24 06:32 - 06:32  (00:00)
test     ssh:notty    178.62.198.209   Wed Dec 24 06:32 - 06:32  (00:00)
test     ssh:notty    178.62.198.209   Wed Dec 24 06:32 - 06:32  (00:00)
test     ssh:notty    178.62.198.209   Wed Dec 24 06:32 - 06:32  (00:00)
test     ssh:notty    178.62.198.209   Wed Dec 24 06:31 - 06:31  (00:00)
test     ssh:notty    178.62.198.209   Wed Dec 24 06:31 - 06:31  (00:00)
test     ssh:notty    178.62.198.209   Wed Dec 24 06:30 - 06:30  (00:00)
test     ssh:notty    178.62.198.209   Wed Dec 24 06:30 - 06:30  (00:00)

## Total intentos de fuerza bruta SSH
sudo grep "Failed password" /var/log/auth.log 2>/dev/null | wc -l
3824

19 178.62.198.209
1 COMMAND=/usr/bin/grep

## Login SSH exitosos en las ultimas 24 horas
grep "Accepted" /var/log/auth.log | grep "$(date '+%b %e')" 2>/dev/null || echo "   No hay logins hoy"
Dec 24 05:30:05 srv987214 sshd[3351333]: Accepted publickey for root from 169.254.0.1 port 47312 ssh2: RSA SHA256:1hI3tzf3he370wUoOHCYD756sTr9+mBjSKjnJQETFJQ
Dec 24 06:01:15 srv987214 sshd[3354970]: Accepted publickey for root from 169.254.0.1 port 34828 ssh2: RSA SHA256:9BgGtG68/Tt1g9kV74rRnldbDGsXv+8K4KTqnLlDpEM
Dec 24 06:33:09 srv987214 sshd[3358622]: Accepted publickey for root from 169.254.0.1 port 39730 ssh2: RSA SHA256:rn53nbAG+wd5wJhKDgetkXvJrmtr4HV0ztpMzqMoziY
Dec 24 06:34:12 srv987214 sshd[3358844]: Accepted publickey for root from 169.254.0.1 port 59938 ssh2: RSA SHA256:aaOoChsR+x3wpdbvUzHP8PyarMgtsjnGec6tbzrQ6kA

## Puertos abiertos actualmente
netstat -tunlp | grep LISTEN | grep -E ":(22|80|443|8000|3306|5432|6379)" | awk '{print $4, $7}'
0.0.0.0:8000 1693542/docker-prox
0.0.0.0:443 758/nginx:
0.0.0.0:22 2163/sshd:
0.0.0.0:80 758/nginx:
:::8000 1693547/docker-prox
:::22 2163/sshd:
:::80 758/nginx:

## Ususarios con sesiones activas
who
root     pts/0        2025-12-24 06:34 (169.254.0.1)

## Procesos sospechosos (no-root, no-www-data)
ps aux | grep -v "^root" | grep -v "^www-data" | grep -v "^USER" | head -10
systemd+     528  0.0  0.1  89364  4236 ?        Ssl  Nov11   0:04 /lib/systemd/systemd-timesyncd
systemd+     638  0.0  0.1  16256  5736 ?        Ss   Nov11   0:05 /lib/systemd/systemd-networkd
systemd+     640  0.0  0.2  26464 11244 ?        Ss   Nov11   0:06 /lib/systemd/systemd-resolved
message+     693  0.0  0.1   8892  4448 ?        Ss   Nov11   0:02 @dbus-daemon --system --address=systemd: --nofork --nopidfile --systemd-activation --syslog-only
syslog       703  0.0  0.1 222404  5348 ?        Ssl  Nov11   0:49 /usr/sbin/rsyslogd -n -iNONE
lxd      1693374  0.0  0.3 216052 15592 ?        Ss   Dec13   0:40 postgres
lxd      1693385  0.3  0.1  37320  5064 ?        Ssl  Dec13  50:22 redis-server *:6379
lxd      1693511  0.0  0.2 216176  8464 ?        Ss   Dec13   0:00 postgres: checkpointer 
lxd      1693512  0.0  0.1 216188  4512 ?        Ss   Dec13   0:06 postgres: background writer 
lxd      1693514  0.0  0.1 216052  6436 ?        Ss   Dec13   0:06 postgres: walwriter 

## Archivos modificados en /root en las ultimas 24 horas
sudo find /root -type f -mtime -2 2>/dev/null | head -10 || echo "   Sin archivos recientes"
/root/.bash_history
/root/.ssh/authorized_keys

## Verificar si existe backdoor comun
✅ No se detectaron backdoors comunes en /tmp