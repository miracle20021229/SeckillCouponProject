#!/usr/bin/env bash
set -euo pipefail
DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO_DIR="$(cd "$DEPLOY_DIR/.." && pwd)"
[[ -f "$REPO_DIR/pom.xml" ]] || { echo '请在源码仓库执行构建。' >&2; exit 1; }
# Maven 在临时容器中运行，下载缓存使用独立 Docker 卷。
docker run --rm --mount "type=bind,source=$REPO_DIR,target=/workspace"   --mount type=volume,source=sky-maven-cache,target=/root/.m2   -w /workspace maven:3.9-eclipse-temurin-17   mvn -B -pl sky-server -am clean package -Pcloud-package "$@"
mkdir -p "$DEPLOY_DIR/app"
cp "$REPO_DIR/sky-server/target/sky-server-1.0-SNAPSHOT.jar" "$DEPLOY_DIR/app/sky-server-1.0-SNAPSHOT.jar"
