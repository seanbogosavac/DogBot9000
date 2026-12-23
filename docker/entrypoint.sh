#!/bin/sh
# Starts as root only to sort out the ownership of the mounted folders, then drops privileges.
# The bot runs as the owner of ./pic (the host user who backs it up) so the files it writes stay
# manageable from the host; when that folder is root-owned (e.g. created by docker), it runs as
# the unprivileged "app" user instead.
set -e

if [ "$(id -u)" = "0" ]; then
    uid=$(stat -c %u /app/pic)
    gid=$(stat -c %g /app/pic)
    if [ "$uid" = "0" ]; then
        uid=10001
        gid=10001
    fi
    chown -R "$uid:$gid" /app/pic /app/logs
    exec setpriv --reuid="$uid" --regid="$gid" --clear-groups "$@"
fi

exec "$@"
