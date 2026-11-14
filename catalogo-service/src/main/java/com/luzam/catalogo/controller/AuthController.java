package com.luzam.catalogo.controller;

import com.luzam.catalogo.config.JwtUtil;
import com.luzam.catalogo.dto.LoginRequest;
import com.luzam.catalogo.dto.LoginResponse;
import com.luzam.catalogo.model.Usuario;
import com.luzam.catalogo.repository.UsuarioRepository;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/auth")
public class AuthController {

    private final UsuarioRepository usuarioRepository;
    private final PasswordEncoder passwordEncoder;
    private final JwtUtil jwtUtil;

    public AuthController(UsuarioRepository usuarioRepository, PasswordEncoder passwordEncoder, JwtUtil jwtUtil) {
        this.usuarioRepository = usuarioRepository;
        this.passwordEncoder = passwordEncoder;
        this.jwtUtil = jwtUtil;
    }

    @PostMapping("/login")
    public ResponseEntity<?> login(@Valid @RequestBody LoginRequest request) {
        Usuario usuario = usuarioRepository.findByUsuarioAndActivoTrue(request.getUsuario()).orElse(null);

        if (usuario == null || !passwordEncoder.matches(request.getPassword(), usuario.getPasswordHash())) {
            return ResponseEntity.status(401).body("Usuario o contraseña incorrectos");
        }

        String token = jwtUtil.generarToken(usuario.getUsuario(), usuario.getRol().name());
        return ResponseEntity.ok(new LoginResponse(token, usuario.getNombre(), usuario.getRol().name()));
    }
}
