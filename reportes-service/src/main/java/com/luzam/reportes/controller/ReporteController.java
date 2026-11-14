package com.luzam.reportes.controller;

import com.luzam.reportes.service.PdfService;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;

@RestController
@RequestMapping("/api/reportes")
public class ReporteController {

    private final PdfService pdfService;

    public ReporteController(PdfService pdfService) {
        this.pdfService = pdfService;
    }

    @GetMapping("/pdf")
    public ResponseEntity<byte[]> generarPdf(@RequestParam Integer lineaId,
                                              @RequestParam String lineaNombre,
                                              HttpServletRequest request) throws Exception {
        String bearerToken = request.getHeader("Authorization");
        byte[] pdf = pdfService.generarPdfDeLinea(lineaId, bearerToken);

        String fecha = LocalDate.now().format(DateTimeFormatter.ISO_LOCAL_DATE);
        String nombreArchivo = "Lista_Precios_" + lineaNombre.replaceAll("\\s+", "_") + "_" + fecha + ".pdf";

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_PDF);
        headers.setContentDisposition(ContentDisposition.attachment().filename(nombreArchivo).build());

        return ResponseEntity.ok().headers(headers).body(pdf);
    }
}
