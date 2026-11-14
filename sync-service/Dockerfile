FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /app
COPY pom.xml .
RUN mvn -q dependency:go-offline
COPY src ./src
RUN mvn -q clean package -DskipTests

FROM eclipse-temurin:17-jre-jammy
WORKDIR /app
RUN addgroup --system app && adduser --system --ingroup app app
COPY --from=build /app/target/sync-service.jar app.jar
COPY legacy-tls.security /app/legacy-tls.security
USER app
EXPOSE 8080
# El ERP es SQL Server 2008 R2: TDS siempre encripta el paquete de login
# (aunque "encrypt=false"), y ese handshake solo lo sabe hacer con TLS
# 1.0/SSLv3. Java 17 bloquea esos protocolos en dos lugares (la lista de
# protocolos ofrecidos y la lista de algoritmos deshabilitados), lo que
# produce el error "SQL Server did not return a response" al conectar.
# Ambos flags reactivan TLS 1.0/1.1 solo en este contenedor (el unico
# que habla con el ERP); el resto del sistema no se toca.
ENTRYPOINT ["java", \
    "-Djdk.tls.client.protocols=TLSv1,TLSv1.1,TLSv1.2", \
    "-Djava.security.properties=/app/legacy-tls.security", \
    "-jar", "app.jar"]
