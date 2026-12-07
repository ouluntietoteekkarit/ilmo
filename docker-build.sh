#!/bin/sh
set -eu

apt-get update
apt-get install -y --no-install-recommends ca-certificates mailutils msmtp-mta
ln -sf /usr/bin/msmtp /usr/lib/sendmail
rm -rf /var/lib/apt/lists/*

groupadd --gid 10001 ilmo
useradd --uid 10001 --gid ilmo --no-create-home --shell /usr/sbin/nologin ilmo
install -d -m 0700 -o ilmo -g ilmo /var/lib/ilmo

python -m venv /opt/venv
pip install --no-cache-dir -r /run/ilmo-requirements.txt

install -d -m 0755 /srv/ilmo/csv
touch /srv/ilmo/auth.conf /etc/msmtprc
