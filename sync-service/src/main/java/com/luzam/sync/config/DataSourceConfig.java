package com.luzam.sync.config;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

import javax.sql.DataSource;

@Configuration
public class DataSourceConfig {

    // --- ERP: solo lectura. Unico datasource del sistema que alcanza al ERP. ---

    @Bean
    public DataSource erpDataSource(
            @Value("${app.datasource.erp.url}") String url,
            @Value("${app.datasource.erp.username}") String username,
            @Value("${app.datasource.erp.password}") String password,
            @Value("${app.datasource.erp.driver-class-name}") String driverClassName,
            @Value("${app.datasource.erp.timeout-segundos}") int timeoutSegundos) {

        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(url);
        config.setUsername(username);
        config.setPassword(password);
        config.setDriverClassName(driverClassName);
        config.setMaximumPoolSize(3);
        config.setReadOnly(true);
        config.setConnectionTimeout(timeoutSegundos * 1000L);
        config.setPoolName("erp-pool-solo-lectura");
        return new HikariDataSource(config);
    }

    @Bean
    public JdbcTemplate erpJdbcTemplate(DataSource erpDataSource) {
        return new JdbcTemplate(erpDataSource);
    }

    // --- Base propia del proyecto: lectura y escritura ---

    @Bean
    public DataSource catalogoDataSource(
            @Value("${app.datasource.catalogo.url}") String url,
            @Value("${app.datasource.catalogo.username}") String username,
            @Value("${app.datasource.catalogo.password}") String password,
            @Value("${app.datasource.catalogo.driver-class-name}") String driverClassName) {

        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(url);
        config.setUsername(username);
        config.setPassword(password);
        config.setDriverClassName(driverClassName);
        config.setMaximumPoolSize(5);
        config.setPoolName("catalogo-pool-lectoescritura");
        return new HikariDataSource(config);
    }

    @Bean
    public JdbcTemplate catalogoJdbcTemplate(DataSource catalogoDataSource) {
        return new JdbcTemplate(catalogoDataSource);
    }

    @Bean
    public PlatformTransactionManager catalogoTransactionManager(DataSource catalogoDataSource) {
        return new DataSourceTransactionManager(catalogoDataSource);
    }
}
