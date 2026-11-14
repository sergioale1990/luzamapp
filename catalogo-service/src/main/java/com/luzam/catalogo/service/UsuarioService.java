package com.luzam.catalogo.service;

import com.luzam.catalogo.dto.UsuarioDTO;
import com.luzam.catalogo.dto.UsuarioRequest;
import com.luzam.catalogo.model.Rol;
import com.luzam.catalogo.model.Usuario;
import com.luzam.catalogo.repository.UsuarioRepository;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.regex.Pattern;

@Service
public class UsuarioService {

    private static final Pattern USUARIO_VALIDO = Pattern.compile("[A-Za-z0-9._-]{3,50}");
    private static final int PASSWORD_MINIMO = 8;
    private static final int PASSWORD_MAXIMO = 72; // limite de BCrypt

    private final UsuarioRepository usuarioRepository;
    private final PasswordEncoder passwordEncoder;

    public UsuarioService(UsuarioRepository usuarioRepository, PasswordEncoder passwordEncoder) {
        this.usuarioRepository = usuarioRepository;
        this.passwordEncoder = passwordEncoder;
    }

    @Transactional(readOnly = true)
    public List<UsuarioDTO> listar() {
        return usuarioRepository.findAllByOrderByUsuarioAsc().stream().map(UsuarioDTO::new).toList();
    }

    @Transactional
    public UsuarioDTO crear(UsuarioRequest request) {
        String nombreUsuario = request.getUsuario() == null ? "" : request.getUsuario().trim();
        if (!USUARIO_VALIDO.matcher(nombreUsuario).matches()) {
            throw new ReglaUsuarioException(400,
                    "El usuario debe tener entre 3 y 50 caracteres: letras, números, punto, guion o guion bajo.");
        }
        if (usuarioRepository.existsByUsuarioIgnoreCase(nombreUsuario)) {
            throw new ReglaUsuarioException(409, "Ya existe un usuario con ese nombre.");
        }
        Usuario nuevo = new Usuario();
        nuevo.setUsuario(nombreUsuario);
        nuevo.setNombre(validarNombre(request.getNombre()));
        nuevo.setRol(validarRol(request.getRol()));
        nuevo.setPasswordHash(passwordEncoder.encode(validarPassword(request.getPassword())));
        nuevo.setActivo(true);
        return new UsuarioDTO(usuarioRepository.save(nuevo));
    }

    /**
     * Cambia nombre, rol y estado. Dos protecciones para que nadie se
     * quede fuera del sistema: un administrador no puede quitarse a si
     * mismo el rol ni desactivarse, y siempre debe quedar al menos un
     * administrador activo.
     */
    @Transactional
    public UsuarioDTO actualizar(Integer id, UsuarioRequest request, String usuarioQueEdita) {
        Usuario usuario = buscar(id);
        Rol nuevoRol = validarRol(request.getRol());
        boolean nuevoActivo = request.getActivo() == null ? usuario.isActivo() : request.getActivo();
        boolean pierdeAdmin = usuario.getRol() == Rol.ADMIN && usuario.isActivo()
                && (nuevoRol != Rol.ADMIN || !nuevoActivo);

        if (pierdeAdmin && usuario.getUsuario().equalsIgnoreCase(usuarioQueEdita)) {
            throw new ReglaUsuarioException(400,
                    "No puedes quitarte el rol de administrador ni desactivar tu propio usuario.");
        }
        if (pierdeAdmin && usuarioRepository.countByRolAndActivoTrue(Rol.ADMIN) <= 1) {
            throw new ReglaUsuarioException(400, "Debe quedar al menos un administrador activo.");
        }
        usuario.setNombre(validarNombre(request.getNombre()));
        usuario.setRol(nuevoRol);
        usuario.setActivo(nuevoActivo);
        return new UsuarioDTO(usuarioRepository.save(usuario));
    }

    /** El administrador asigna una contrasena nueva (no necesita la anterior). */
    @Transactional
    public void restablecerPassword(Integer id, String nueva) {
        Usuario usuario = buscar(id);
        usuario.setPasswordHash(passwordEncoder.encode(validarPassword(nueva)));
        usuarioRepository.save(usuario);
    }

    /** Cada usuario cambia la suya, demostrando que conoce la actual. */
    @Transactional
    public void cambiarPasswordPropia(String nombreUsuario, String actual, String nueva) {
        Usuario usuario = usuarioRepository.findByUsuarioAndActivoTrue(nombreUsuario)
                .orElseThrow(() -> new ReglaUsuarioException(404, "Usuario no encontrado."));
        if (actual == null || !passwordEncoder.matches(actual, usuario.getPasswordHash())) {
            throw new ReglaUsuarioException(400, "La contraseña actual no es correcta.");
        }
        String validada = validarPassword(nueva);
        if (passwordEncoder.matches(validada, usuario.getPasswordHash())) {
            throw new ReglaUsuarioException(400, "La contraseña nueva debe ser distinta de la actual.");
        }
        usuario.setPasswordHash(passwordEncoder.encode(validada));
        usuarioRepository.save(usuario);
    }

    private Usuario buscar(Integer id) {
        return usuarioRepository.findById(id)
                .orElseThrow(() -> new ReglaUsuarioException(404, "Usuario no encontrado."));
    }

    private String validarNombre(String nombre) {
        String limpio = nombre == null ? "" : nombre.trim();
        if (limpio.isEmpty() || limpio.length() > 150) {
            throw new ReglaUsuarioException(400, "Indica el nombre completo (máximo 150 caracteres).");
        }
        return limpio;
    }

    private Rol validarRol(String rol) {
        try {
            return Rol.valueOf(rol == null ? "" : rol.trim().toUpperCase());
        } catch (IllegalArgumentException ex) {
            throw new ReglaUsuarioException(400, "Rol inválido. Usa ADMIN, VENTAS o GERENCIA.");
        }
    }

    private String validarPassword(String password) {
        if (password == null || password.length() < PASSWORD_MINIMO || password.length() > PASSWORD_MAXIMO) {
            throw new ReglaUsuarioException(400,
                    "La contraseña debe tener entre " + PASSWORD_MINIMO + " y " + PASSWORD_MAXIMO + " caracteres.");
        }
        return password;
    }

    /** Regla de negocio incumplida; el controlador la devuelve como texto con su codigo HTTP. */
    public static class ReglaUsuarioException extends RuntimeException {
        private final int estado;

        public ReglaUsuarioException(int estado, String mensaje) {
            super(mensaje);
            this.estado = estado;
        }

        public int getEstado() { return estado; }
    }
}
