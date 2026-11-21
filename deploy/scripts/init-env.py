#!/usr/bin/env python3
"""Create private env files. Existing Docker credentials are never overwritten."""
from pathlib import Path
import argparse
import os
import secrets

ROOT = Path(__file__).resolve().parent.parent


def read_env(path):
    values = {}
    for line in path.read_text().splitlines():
        if line.strip() and not line.lstrip().startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            values[key.strip()] = value
    return values


def private_write(path, text):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as stream:
        stream.write(text)
    path.chmod(0o600)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refresh-idea', action='store_true',
                        help='Regenerate idea.env from docker.env, overwriting idea.env.')
    args = parser.parse_args()
    docker = ROOT / 'env/docker.env'
    if not docker.exists():
        text = (ROOT / 'env/docker.env.example').read_text()
        for key in ['MYSQL_APP_PASSWORD', 'MYSQL_ROOT_PASSWORD', 'REDIS_CACHE_PASSWORD',
                    'REDIS_SECKILL_PASSWORD', 'ADMIN_JWT_SECRET', 'USER_JWT_SECRET']:
            text = text.replace('CHANGE_ME_' + key, secrets.token_hex(48 if 'JWT' in key else 24))
        private_write(docker, text)
        print('Created env/docker.env with new credentials.')
    values = read_env(docker)
    idea = ROOT / 'env/idea.env'
    if not idea.exists() or args.refresh_idea:
        lines = ['# Load explicitly in IDEA; this is not a shell script.',
                 'SPRING_PROFILES_ACTIVE=cloud,local',
                 'SPRING_CONFIG_ADDITIONAL_LOCATION=' + (ROOT / 'config/app').as_uri() + '/',
                 'MYSQL_HOST=127.0.0.1', 'REDIS_CACHE_HOST=127.0.0.1',
                 'REDIS_SECKILL_HOST=127.0.0.1', 'ROCKETMQ_NAME_SERVER=127.0.0.1:9876']
        for key in ['MYSQL_PORT', 'MYSQL_DATABASE', 'MYSQL_USER', 'MYSQL_PASSWORD',
                    'REDIS_CACHE_PORT', 'REDIS_CACHE_PASSWORD', 'REDIS_SECKILL_PORT',
                    'REDIS_SECKILL_PASSWORD', 'SKY_JWT_ADMIN_SECRET_KEY',
                    'SKY_JWT_USER_SECRET_KEY', 'ALIOSS_ENDPOINT', 'ALIOSS_BUCKET_NAME',
                    'ALIOSS_ACCESS_KEY_ID', 'ALIOSS_ACCESS_KEY_SECRET', 'WECHAT_APPID',
                    'WECHAT_SECRET', 'MAP_KEY', 'MAP_ADMIN_ADDRESS']:
            lines.append(key + '=' + values.get(key, ''))
        private_write(idea, '\n'.join(lines) + '\n')
        print('Created env/idea.env. Re-import it into IDEA after changes.')
    else:
        print('Existing env files preserved; --refresh-idea explicitly regenerates IDEA settings.')


if __name__ == '__main__':
    main()
