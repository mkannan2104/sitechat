#!/usr/bin/env bash
# Start / stop the five local test websites used by the crawler tests.
#  5200 static HTML (python http.server)   5201 React SPA (vite preview, CSR, no sitemap)
#  5202 Vue+Vite SPA                        5203 Next.js SSR     5204 PHP (docker php:cli-alpine)
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; T="$ROOT/testsites"; RUN="$ROOT/run"; mkdir -p "$RUN"
start() {
  (cd "$T/html-site" && nohup python3 -m http.server 5200 --bind 127.0.0.1 >"$RUN/site-html.log" 2>&1 & echo $! >"$RUN/site-html.pid")
  (cd "$T/react-spa" && nohup npm run preview >"$RUN/site-react.log" 2>&1 & echo $! >"$RUN/site-react.pid")
  (cd "$T/vue-vite" && nohup npm run preview >"$RUN/site-vue.log" 2>&1 & echo $! >"$RUN/site-vue.pid")
  (cd "$T/next-ssr" && nohup npm run start >"$RUN/site-next.log" 2>&1 & echo $! >"$RUN/site-next.pid")
  docker rm -f chatbot-ai-testphp >/dev/null 2>&1
  docker run -d --name chatbot-ai-testphp -p 127.0.0.1:5204:8080 -v "$T/php-site":/app -w /app php:8.3-cli-alpine php -S 0.0.0.0:8080 >/dev/null
}
stop() {
  for n in html react vue next; do
    [ -f "$RUN/site-$n.pid" ] && pkill -P "$(cat "$RUN/site-$n.pid")" 2>/dev/null; [ -f "$RUN/site-$n.pid" ] && kill "$(cat "$RUN/site-$n.pid")" 2>/dev/null; rm -f "$RUN/site-$n.pid"
  done
  docker rm -f chatbot-ai-testphp >/dev/null 2>&1
}
case "$1" in start) start;; stop) stop;; *) echo "usage: $0 start|stop";; esac
