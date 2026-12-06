# Pruebas de rendimiento: credenciales C2PA y protección tipo Glaze

Fecha de ejecución: 2026-11-30. Equipo: Apple M5, 16 GB de memoria, macOS, Python 3.9, PyTorch 2.8.0 con MPS, diffusers 0.36.0.

Script: `backend/scripts/benchmark.py`. Datos en bruto: `backend/results/benchmark_c2pa_perf.csv`, `benchmark_c2pa_tamper.csv`, `benchmark_c2pa_transforms.csv` y `benchmark_glaze.csv`.

Para repetirlas, desde `backend/`:

```
python -m scripts.benchmark c2pa --reps 10
python -m scripts.benchmark glaze --reps 3
```

## Método

- Imagen de entrada: `frontend/public/examples/original.png`, reescalada al lado mayor indicado en cada prueba. Es una sola imagen, así que las métricas de calidad no son un promedio sobre un conjunto.
- C2PA: firma con el certificado de prueba de `backend/scripts/certs` (RSA-PSS, PS256), sin cadena de confianza real. Cada medición se repitió 10 veces tras un calentamiento. Se reporta la mediana y el percentil 95.
- Glaze: `ImageProtector.compare` con el VAE `stabilityai/sd-vae-ft-mse` en MPS, 30 pasos PGD, trabajo a 512 px. Cada configuración se repitió 3 veces tras un calentamiento (el calentamiento solo se hizo en la primera). Intensidades: baja (epsilon 4), media (8), alta (16).
- La marca de agua visible se mide con las mismas métricas y sirve de línea base.

## C2PA: tiempo de firma y lectura

Tiempos en milisegundos, mediana de 10 repeticiones. "Lectura" valida firma e integridad con `read_c2pa`. "Sin manifiesto" es la lectura de la misma imagen sin firmar.

| Formato | Lado (px) | Entrada (KB) | Firmada (KB) | Firma | Firma p95 | Lectura | Sin manifiesto | Firmas por segundo |
|---|---|---|---|---|---|---|---|---|
| JPEG | 512 | 24 | 38 | 22,4 | 22,8 | 5,5 | 4,1 | 44,6 |
| PNG | 512 | 156 | 169 | 33,6 | 33,7 | 14,6 | 0,4 | 29,8 |
| WebP | 512 | 14 | 27 | 21,2 | 21,6 | 2,5 | 0,1 | 47,2 |
| JPEG | 1080 | 122 | 136 | 30,7 | 31,1 | 21,9 | 20,2 | 32,6 |
| PNG | 1080 | 684 | 697 | 78,3 | 79,7 | 59,6 | 0,8 | 12,8 |
| WebP | 1080 | 93 | 106 | 28,1 | 28,5 | 9,5 | 0,1 | 35,6 |
| JPEG | 2048 | 409 | 422 | 55,2 | 56,0 | 69,6 | 67,3 | 18,1 |
| PNG | 2048 | 1904 | 1917 | 181,0 | 183,0 | 157,0 | 2,0 | 5,5 |
| WebP | 2048 | 219 | 232 | 38,0 | 38,4 | 19,3 | 0,1 | 26,3 |
| JPEG | 4000 | 1084 | 1097 | 109,6 | 110,8 | 175,4 | 173,1 | 9,1 |
| PNG | 4000 | 4998 | 5011 | 435,2 | 451,5 | 410,9 | 4,8 | 2,3 |
| WebP | 4000 | 534 | 547 | 64,5 | 66,1 | 45,2 | 0,1 | 15,5 |

Observaciones:

- El manifiesto agrega 13,2 KB fijos, sin importar formato ni tamaño.
- El costo crece con el tamaño de la imagen. PNG es el más lento en firma y lectura. WebP es el más rápido.
- En JPEG, buscar un manifiesto que no existe cuesta casi lo mismo que validar uno (20,2 ms frente a 21,9 ms a 1080 px). En PNG y WebP la búsqueda sin manifiesto es casi gratis.
- Las 12 firmas se validaron correctamente (`valid=True`).

## C2PA: detección de manipulación

Se alteró un byte en la zona de píxeles (al 25 % y al 60 % del archivo) de una imagen de 1080 px firmada.

| Formato | Alteración | Manifiesto presente | Firma válida | Detectada |
|---|---|---|---|---|
| JPEG | 25 % | sí | no | sí |
| JPEG | 60 % | sí | no | sí |
| PNG | 25 % | sí | no | sí |
| PNG | 60 % | sí | no | sí |
| WebP | 25 % | sí | no | sí |
| WebP | 60 % | sí | no | sí |

Las 6 alteraciones se detectaron con `asset hash error ... Hashes do not match`.

## C2PA: transformaciones

Se pasó la suite de resistencia (`core/resistance_suite.py`) sobre imágenes firmadas de 1080 y 2048 px en JPEG, PNG y WebP, con 8 transformaciones: JPEG calidad 50 y 75, remuestreo a 1080 px, recorte del 5 %, cambio a PNG, a JPEG y a WebP, y captura de pantalla simulada.

Resultado: el manifiesto C2PA no sobrevivió en ninguna de las 48 combinaciones. Pillow no escribe JUMBF, así que cualquier recodificación lo pierde, incluso la que conserva EXIF, XMP y el perfil ICC. La columna `metadata` del CSV dice "no aplica" porque las imágenes firmadas de esta prueba no tenían EXIF ni XMP.

Tiempo de la suite completa (con marca de agua, 8 transformaciones):

| Formato | 1080 px | 2048 px |
|---|---|---|
| JPEG | 0,86 s | 2,59 s |
| PNG | 1,07 s | 3,19 s |
| WebP | 1,02 s | 2,94 s |

## Glaze: tiempo, memoria y eficacia

SSIM humano: protegida frente a original (más alto es menos visible). SSIM del modelo: reconstrucción del VAE de la protegida frente a la de la original (más bajo es más efecto sobre el modelo). La brecha es SSIM humano menos SSIM del modelo: positiva significa que el cambio afecta más al modelo que a una persona.

| Entrada (px) | Intensidad | Total (s) | Solo cloak (s) | PSNR (dB) | SSIM humano | SSIM modelo | SSIM modelo tras JPEG 75 | Brecha |
|---|---|---|---|---|---|---|---|---|
| 512 | media | 27,7 | 23,5 | 34,82 | 0,8640 | 0,8254 | 0,8729 | 0,0386 |
| 1024 | baja | 31,4 | 27,4 | 40,57 | 0,9544 | 0,8872 | 0,8954 | 0,0672 |
| 1024 | media | 34,7 | 28,1 | 35,42 | 0,8856 | 0,8304 | 0,8384 | 0,0552 |
| 1024 | alta | 35,3 | 28,6 | 29,85 | 0,7294 | 0,7549 | 0,7551 | -0,0255 |
| 2048 | media | 37,3 | 29,2 | 35,34 | 0,8850 | 0,8310 | 0,8298 | 0,0540 |

Marca de agua visible (línea base):

| Entrada (px) | SSIM humano | SSIM modelo | SSIM modelo tras JPEG 75 | Brecha |
|---|---|---|---|---|
| 512 | 0,8569 | 0,8250 | 0,8156 | 0,0319 |
| 1024 | 0,8445 | 0,8095 | 0,8006 | 0,0350 |
| 2048 | 0,8396 | 0,8052 | 0,7993 | 0,0344 |

Otros valores:

- Carga del VAE: 1,57 s.
- Memoria asignada por el driver MPS: unos 4,5 GB (4536 MB, 4526 MB en la última). RSS máximo del proceso: 342 MB. Son picos acumulados de todo el proceso, no por configuración.
- Percentil 95 del tiempo total: entre 28,6 y 37,6 s.

Observaciones:

- El tiempo casi no depende del tamaño de entrada (de 27,7 a 37,3 s entre 512 y 2048 px) porque la perturbación se calcula a 512 px y se amplía. El costo dominante son los 30 pasos de PGD (23,5 a 29,2 s).
- La intensidad baja tiene la mejor brecha (0,067) con la menor pérdida visible (SSIM humano 0,954, PSNR 40,6 dB).
- La media tiene brecha 0,055 a 0,054, mayor que la de la marca de agua (0,032 a 0,035), con más pérdida visible que la baja.
- La alta tiene brecha negativa: degrada la imagen para una persona (SSIM 0,729) más que para el modelo (0,755). No se justifica con esta imagen.
- La recompresión JPEG 75 no deshace el efecto sobre el modelo: el SSIM del modelo cambia entre -0,001 y +0,05, y la mayor subida es a 512 px.
- La marca de agua pierde algo más de efecto tras JPEG 75 (por ejemplo 0,8095 a 0,8006 a 1024 px).

## Límites

- Una sola imagen de entrada, 3 repeticiones por configuración de Glaze y una por tamaño de entrada. No hay intervalos de confianza para las métricas de calidad, solo para el tiempo.
- El SSIM del modelo mide cuánto cambia la reconstrucción del VAE. No demuestra que un modelo generativo deje de imitar un estilo.
- Los tiempos son de un M5 con MPS. En CPU serán mayores, y el uso de memoria del driver MPS no es comparable con el de otros equipos.
- La firma C2PA usa un certificado de prueba fuera de cualquier lista de confianza. La validación de la cadena no se evaluó.
- La memoria es un máximo del proceso y no se midió por configuración.
- Las transformaciones de la suite miden el mejor caso: Pillow copia EXIF, XMP e ICC. Una herramienta que borra metadatos a propósito pierde más.
