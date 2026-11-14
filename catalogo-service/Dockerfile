# Etapa de compilación
FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /app
COPY pom.xml .
RUN mvn -q dependency:go-offline
COPY src ./src
RUN mvn -q clean package -DskipTests

# Etapa de ejecución
FROM eclipse-temurin:17-jre-jammy
WORKDIR /app
RUN addgroup --system app && adduser --system --ingroup app app
COPY --from=build /app/target/catalogo-service.jar app.jar
RUN mkdir -p /data/imagenes && chown -R app:app /data/imagenes
USER app
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "app.jar"]
