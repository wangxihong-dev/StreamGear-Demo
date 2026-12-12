#!/usr/bin/env bash
# ============================================================
# StreamGear MySQL 定时备份脚本（Linux 宿主机 crontab 调用）
# 部署说明见 docs/deployment.md 第 5 节
#   crontab 示例（每天 23:30，保留 30 天）：
#   30 23 * * * /opt/streamgear/deploy/backup/db_backup.sh 30 >> /var/log/streamgear-backup.log 2>&1
# 恢复：
#   gunzip -c streamgear_YYYYMMDD_HHMMSS.sql.gz | docker exec -i streamgear-mysql \
#     sh -c 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE"'
# ============================================================
set -euo pipefail

KEEP_DAYS="${1:-30}"
CONTAINER="streamgear-mysql"
BACKUP_DIR="${BACKUP_DIR:-/data/streamgear-backup/db}"

mkdir -p "$BACKUP_DIR"
TS="$(date +%Y%m%d_%H%M%S)"
OUT="$BACKUP_DIR/streamgear_$TS.sql.gz"

# --single-transaction：InnoDB 一致性快照不锁表；--routines/--triggers 备份全部对象
docker exec "$CONTAINER" sh -c \
  'exec mysqldump --single-transaction --routines --triggers \
     -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE"' \
  | gzip > "$OUT"

echo "[$(date '+%F %T')] backup ok: $OUT ($(du -h "$OUT" | cut -f1))"
find "$BACKUP_DIR" -name 'streamgear_*.sql.gz' -mtime "+$KEEP_DAYS" -delete
