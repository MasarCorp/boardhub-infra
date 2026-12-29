# Runtime stage of boardhub/Dockerfile, fed a JAR built on the host (mvn -DskipTests package) from
# the same origin/develop worktree. reset.sh uses it because the in-Docker Maven stage re-downloads
# every dependency and takes far longer on a shared Docker VM; the runtime image is the same.
FROM eclipse-temurin:21-jre-alpine
RUN apk add --no-cache wget && \
    addgroup -S app && \
    adduser -S -G app app
WORKDIR /app
COPY app.jar app.jar
USER app
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=5 \
  CMD wget --quiet --tries=1 --spider http://localhost:8080/api/actuator/health || exit 1
ENV JAVA_OPTS="-XX:+UseContainerSupport -XX:MaxRAMPercentage=75 -XX:+ExitOnOutOfMemoryError"
ENTRYPOINT ["sh","-c","exec java $JAVA_OPTS -jar /app/app.jar"]
