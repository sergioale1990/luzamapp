package com.luzam.catalogo.service;

import com.luzam.catalogo.dto.UsuarioRequest;
import com.luzam.catalogo.model.Rol;
import com.luzam.catalogo.model.Usuario;
import com.luzam.catalogo.repository.UsuarioRepository;
import com.luzam.catalogo.service.UsuarioService.ReglaUsuarioException;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

class UsuarioServiceTest {

    private UsuarioRepository repositorio;
    private PasswordEncoder encoder;
    private UsuarioService servicio;

    @BeforeEach
    void preparar() {
        repositorio = mock(UsuarioRepository.class);
        encoder = new BCryptPasswordEncoder(4);
        servicio = new UsuarioService(repositorio, encoder);
        when(repositorio.save(any(Usuario.class))).thenAnswer(inv -> inv.getArgument(0));
    }

    private Usuario usuario(String nombre, Rol rol) {
        Usuario u = new Usuario();
        u.setUsuario(nombre);
        u.setNombre(nombre);
        u.setRol(rol);
        u.setPasswordHash(encoder.encode("ClaveActual1"));
        return u;
    }

    private UsuarioRequest pedido(String usuario, String nombre, String rol, String password, Boolean activo) {
        UsuarioRequest r = new UsuarioRequest();
        r.setUsuario(usuario);
        r.setNombre(nombre);
        r.setRol(rol);
        r.setPassword(password);
        r.setActivo(activo);
        return r;
    }

    @Test
    void creaUsuarioConLosTresRoles() {
        for (String rol : new String[]{"ADMIN", "VENTAS", "GERENCIA"}) {
            var dto = servicio.crear(pedido("ana.perez", "Ana Pérez", rol, "Segura123", null));
            assertEquals(rol, dto.getRol());
            assertTrue(dto.isActivo());
        }
    }

    @Test
    void rechazaRolAntiguoUsuarioRepetidoYClaveCorta() {
        assertEquals(400, assertThrows(ReglaUsuarioException.class,
                () -> servicio.crear(pedido("ana", "Ana", "VENDEDOR", "Segura123", null))).getEstado());
        assertEquals(400, assertThrows(ReglaUsuarioException.class,
                () -> servicio.crear(pedido("ana", "Ana", "VENTAS", "corta", null))).getEstado());
        assertEquals(400, assertThrows(ReglaUsuarioException.class,
                () -> servicio.crear(pedido("a b", "Ana", "VENTAS", "Segura123", null))).getEstado());
        when(repositorio.existsByUsuarioIgnoreCase("ana")).thenReturn(true);
        assertEquals(409, assertThrows(ReglaUsuarioException.class,
                () -> servicio.crear(pedido("ana", "Ana", "VENTAS", "Segura123", null))).getEstado());
        verify(repositorio, never()).save(any());
    }

    @Test
    void unAdminNoPuedeDegradarseNiDesactivarse() {
        when(repositorio.findById(1)).thenReturn(Optional.of(usuario("admin", Rol.ADMIN)));
        when(repositorio.countByRolAndActivoTrue(Rol.ADMIN)).thenReturn(3L);
        assertThrows(ReglaUsuarioException.class,
                () -> servicio.actualizar(1, pedido(null, "Admin", "VENTAS", null, true), "admin"));
        assertThrows(ReglaUsuarioException.class,
                () -> servicio.actualizar(1, pedido(null, "Admin", "ADMIN", null, false), "ADMIN"));
        // Si puede cambiar su propio nombre.
        assertEquals("Nuevo nombre",
                servicio.actualizar(1, pedido(null, "Nuevo nombre", "ADMIN", null, true), "admin").getNombre());
    }

    @Test
    void siempreQuedaUnAdministradorActivo() {
        when(repositorio.findById(2)).thenReturn(Optional.of(usuario("otro", Rol.ADMIN)));
        when(repositorio.countByRolAndActivoTrue(Rol.ADMIN)).thenReturn(1L);
        assertThrows(ReglaUsuarioException.class,
                () -> servicio.actualizar(2, pedido(null, "Otro", "GERENCIA", null, true), "admin"));
        when(repositorio.countByRolAndActivoTrue(Rol.ADMIN)).thenReturn(2L);
        assertEquals("GERENCIA",
                servicio.actualizar(2, pedido(null, "Otro", "GERENCIA", null, true), "admin").getRol());
    }

    @Test
    void cambioDeRolYDesactivacionDeOtrosUsuarios() {
        Usuario vendedor = usuario("luis", Rol.VENTAS);
        when(repositorio.findById(5)).thenReturn(Optional.of(vendedor));
        var dto = servicio.actualizar(5, pedido(null, "Luis", "gerencia", null, false), "admin");
        assertEquals("GERENCIA", dto.getRol());
        assertFalse(dto.isActivo());
    }

    @Test
    void cambioDeClavePropiaExigeLaActual() {
        Usuario u = usuario("luis", Rol.VENTAS);
        when(repositorio.findByUsuarioAndActivoTrue("luis")).thenReturn(Optional.of(u));
        assertThrows(ReglaUsuarioException.class,
                () -> servicio.cambiarPasswordPropia("luis", "equivocada", "OtraClave99"));
        assertThrows(ReglaUsuarioException.class,
                () -> servicio.cambiarPasswordPropia("luis", "ClaveActual1", "ClaveActual1"));
        servicio.cambiarPasswordPropia("luis", "ClaveActual1", "OtraClave99");
        assertTrue(encoder.matches("OtraClave99", u.getPasswordHash()));
    }

    @Test
    void elAdminRestableceSinConocerLaAnterior() {
        Usuario u = usuario("luis", Rol.VENTAS);
        when(repositorio.findById(5)).thenReturn(Optional.of(u));
        servicio.restablecerPassword(5, "Temporal2026");
        assertTrue(encoder.matches("Temporal2026", u.getPasswordHash()));
        assertThrows(ReglaUsuarioException.class, () -> servicio.restablecerPassword(5, "1234"));
    }
}
