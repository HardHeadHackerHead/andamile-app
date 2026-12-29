FROM joseluisq/static-web-server:2-alpine
COPY sws.toml /sws.toml
COPY site /public
CMD ["sh", "-c", "SERVER_PORT=${PORT:-8080} SERVER_HOST=0.0.0.0 exec static-web-server -w /sws.toml"]
