package com.luzam.catalogo.config;

import com.luzam.catalogo.security.JwtAuthFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.MediaType;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;

@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class SecurityConfig {

    private final JwtAuthFilter jwtAuthFilter;

    public SecurityConfig(JwtAuthFilter jwtAuthFilter) {
        this.jwtAuthFilter = jwtAuthFilter;
    }

    @Bean
    public PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    /**
     * Sin esto, Spring Security devuelve 403 tanto para "no autenticado /
     * token vencido" como para "autenticado pero sin el rol necesario",
     * porque el entry point por defecto en un setup stateless (sin
     * formLogin/httpBasic) es Http403ForbiddenEntryPoint. El frontend
     * necesita distinguir: 401 = sesión vencida (redirige a /login),
     * 403 = no tenés permiso para esto (se queda en la pantalla).
     */
    @Bean
    public AuthenticationEntryPoint authenticationEntryPoint() {
        return (request, response, authException) -> {
            response.setContentType(MediaType.APPLICATION_JSON_VALUE);
            response.setStatus(401);
            response.getWriter().write("{\"error\":\"No autenticado o sesión expirada\"}");
        };
    }

    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http
            .csrf(csrf -> csrf.disable())
            .sessionManagement(sm -> sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .exceptionHandling(ex -> ex.authenticationEntryPoint(authenticationEntryPoint()))
            .authorizeHttpRequests(auth -> auth
                // /error debe quedar libre: si no, un forward interno a esa
                // ruta (p.ej. por una excepcion no controlada al armar la
                // respuesta) llega sin contexto de autenticacion propio y el
                // AuthenticationEntryPoint lo convierte en un 401 falso,
                // disfrazando un error real de servidor como "sesion vencida"
                // y mandando al usuario al login sin motivo.
                .requestMatchers("/api/auth/**", "/actuator/health", "/error").permitAll()
                // Listas de precios: las consultan los tres roles (ver Rol).
                // /api/orden/** (lectura) lo necesita reportes-service con el
                // token del usuario que pide el PDF; guardar un orden nuevo es
                // exclusivo de ADMIN y cae bajo /api/admin/orden/**.
                .requestMatchers("/api/lineas/**", "/api/productos/**", "/api/orden/**")
                    .hasAnyRole("ADMIN", "VENTAS", "GERENCIA")
                // Panel de administracion, usuarios y sincronizacion: solo ADMIN.
                .requestMatchers("/api/admin/**", "/api/sincronizacion/**").hasRole("ADMIN")
                // /api/cuenta/** (cambiar la propia contraseña) cae en la regla
                // final: cualquier usuario autenticado.
                .anyRequest().authenticated()
            )
            .addFilterBefore(jwtAuthFilter, UsernamePasswordAuthenticationFilter.class);

        return http.build();
    }
}
