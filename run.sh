#!/bin/bash

APP_DIR="/Py/cpb-newcustomer"
LOG_DIR="$APP_DIR/logs"
PID_FILE="$APP_DIR/app.pid"

mkdir -p $LOG_DIR

case "$1" in
  start)
    if [ -f "$PID_FILE" ] && kill -0 $(cat $PID_FILE) 2>/dev/null; then
      echo "⚠️  Already running PID=$(cat $PID_FILE)"
      exit 1
    fi
    cd $APP_DIR
    nohup gunicorn -c gunicorn.conf.py app:app \
      >> $LOG_DIR/gunicorn.log 2>&1 &
    echo $! > $PID_FILE
    echo "✅ Started PID=$(cat $PID_FILE)"
    ;;

  stop)
    if [ -f "$PID_FILE" ]; then
      kill $(cat $PID_FILE)
      rm $PID_FILE
      echo "🛑 Stopped"
    else
      echo "⚠️  Not running"
    fi
    ;;

  restart)
    $0 stop
    sleep 1
    $0 start
    ;;

  status)
    if [ -f "$PID_FILE" ] && kill -0 $(cat $PID_FILE) 2>/dev/null; then
      echo "✅ Running PID=$(cat $PID_FILE)"
    else
      echo "🛑 Not running"
    fi
    ;;

  log)
    tail -f $LOG_DIR/app.log
    ;;

  *)
    echo "Usage: $0 {start|stop|restart|status|log}"
    exit 1
    ;;
esac