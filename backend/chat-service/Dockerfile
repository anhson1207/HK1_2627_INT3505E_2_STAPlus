# syntax=docker/dockerfile:1.7
# Multi-stage Dockerfile for STAPlus CRM — chat-service
# Supports linux/amd64 and linux/arm64 (compiles portable JVM JAR natively on $BUILDPLATFORM)

FROM --platform=$BUILDPLATFORM eclipse-temurin:21-jdk-jammy AS builder
WORKDIR /build

COPY .mvn/ .mvn/
COPY mvnw pom.xml ./
RUN sed -i 's/\r$//' mvnw && chmod +x mvnw

COPY src/ src/
RUN --mount=type=cache,id=staplus-m2,target=/root/.m2 \
    ./mvnw clean package -DskipTests -B -Dmaven.wagon.http.retryHandler.count=3 && \
    JAR_FILE=$(ls target/*.jar | grep -v '\.original$' | head -n 1) && \
    cp "$JAR_FILE" /build/app.jar

FROM eclipse-temurin:21-jre-alpine AS runtime

ARG APP_VERSION=1.0.1
ARG GIT_SHA=unknown
ARG BUILD_DATE=unknown

LABEL org.opencontainers.image.title="STAPlus CRM — Internal Chat & WebSocket Service" \
      org.opencontainers.image.description="Spring Boot 3 / Java 21 microservice (chat-service) for STAPlus CRM" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.source="https://github.com/anhson1207/HK1_2627_INT3505E_2_STAPlus" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.created="${BUILD_DATE}"

WORKDIR /app

# Install tzdata for Asia/Ho_Chi_Minh timezone support & run as non-root user
RUN apk upgrade --no-cache && apk add --no-cache tzdata && \
    addgroup -S -g 1001 appuser && \
    adduser -S -u 1001 -G appuser -s /sbin/nologin appuser

COPY --from=builder /build/app.jar /app/app.jar
RUN mkdir -p /app/uploads/chat && chown -R appuser:appuser /app

USER appuser

ENV SERVER_PORT=8086
ENV JAVA_OPTS="-XX:+UseContainerSupport -XX:MaxRAMPercentage=75.0 -XX:+ExitOnOutOfMemoryError -Djava.security.egd=file:/dev/./urandom"

EXPOSE 8086
STOPSIGNAL SIGTERM

HEALTHCHECK --interval=15s --timeout=5s --start-period=45s --retries=5 \
    CMD nc -z 127.0.0.1 8086 || exit 1

ENTRYPOINT ["sh", "-c", "exec java $JAVA_OPTS -jar /app/app.jar"]
