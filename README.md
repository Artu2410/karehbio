# KarehBio

MVP de análisis biomecánico markerless mediante cámara. El primer prototipo procesa una pose corporal en tiempo real con MediaPipe Pose y muestra ROM aproximado de rodilla y hombro, además de una heurística de desplazamiento frontal de rodilla.

## Estructura

- `src/core`: detección de pose, métricas geométricas 2D/3D, calibración y modelos ideales.
- `src/core/test_catalog.py`: catálogo parametrizado de protocolos biomecánicos.
- `assets/model_viewer.html`: visor Three.js desacoplado Real vs. Ideal.
- `src/database`: persistencia SQLite de pacientes y evaluaciones.
- `src/ui`: dashboard multiplataforma inicial con Flet.
- `src/utils`: exportación inicial de informes PDF.
- `data`: salida local de reportes.

## Instalación

```bash
py -3.12 -m venv .venv
.venv\\Scripts\\activate
python -m pip install -r requirements.txt
```

En PowerShell, si el entorno ya existe, actívalo con:

```powershell
.\\.venv\\Scripts\\Activate.ps1
```

Comprueba que `python --version` muestre Python 3.12.x antes de ejecutar la aplicación. El Python global 3.14 y MediaPipe 1.x no son compatibles con el detector Legacy incluido en este MVP.

## Ejecución

```bash
python main.py
```

Presiona `q` para cerrar la ventana de cámara.

Para abrir el dashboard de pacientes y evaluaciones:

```bash
python main.py --ui
```

Para probarlo desde un celular conectado a la misma red Wi-Fi:

```powershell
python main.py --web
```

Abre en el celular `http://IP_DEL_PC:8550`, usando la dirección IPv4 local
que muestra `ipconfig` (por ejemplo `http://192.168.1.25:8550`). La página pide
el **código de acceso** que aparece en la ventana donde ejecutaste el comando;
cambia en cada inicio. Para fijar uno propio (8 caracteres o más), define la
variable de entorno `KAREHBIO_ACCESS_CODE`. Úsalo solo en una red de confianza:
la conexión no va cifrada. El modo web
usa la cámara del PC donde corre KarehBio; acceder a la cámara del teléfono
requiere una integración móvil específica.

También puedes usar el celular como cámara IP sin Flutter. Inicia DroidCam o
IP Webcam en el teléfono y copia su URL de video, por ejemplo
`http://192.168.0.105:4747/video`. Luego ejecuta:

```powershell
python main.py --ui --camera-url http://192.168.0.105:4747/video
```

Para el modo web:

```powershell
python main.py --web --camera-url http://192.168.0.105:4747/video
```

Alternativamente, configura la variable de entorno:

```powershell
$env:KAREHBIO_CAMERA_URL = "http://192.168.0.105:4747/video"
python main.py --ui
```

El teléfono y la PC deben estar en la misma red. Si no se especifica una URL,
KarehBio usa la cámara local `0`.

Nota sobre la cámara nativa del celular: abrir `http://IP_DEL_PC:8550` muestra
el dashboard, pero no solicita la cámara del teléfono. La implementación actual
usa OpenCV en la PC y no incluye un control JavaScript `getUserMedia()` dentro
de Flet. `chrome://flags` puede relajar la política de seguridad en algunos
dispositivos, pero no agrega ese código ni garantiza que funcione. Para cámara
nativa móvil se requiere un cliente web con JavaScript que envíe frames al
backend, o una aplicación Android/iOS nativa.

Para DroidCam por USB, usa el índice de la webcam virtual que aparezca en
Windows, normalmente `1` o `2`:

```powershell
python main.py --ui --camera-url 1
```

Si la conexión Wi-Fi falla, prueba primero desde la PC:

```powershell
ping IP_DEL_TELEFONO
```

También abre la dirección base de la aplicación en el navegador del PC. Si
no responde, revisa que ambos dispositivos estén en la misma red principal,
sin red de invitados ni aislamiento de clientes.

El dashboard permite buscar pacientes por DNI, guardar sus datos, seleccionar
zona y segmento anatómico y consultar el historial. Las evaluaciones creadas
desde la UI quedan pendientes de captura hasta conectar el flujo de cámara con
las métricas del segmento seleccionado.

La ficha solicita fecha de nacimiento en formato `AAAA-MM-DD` y calcula la edad
automáticamente. Para capturar una medición hay que seleccionar el segmento
específico, no solo la zona corporal.

El catálogo actual incluye valgo/varo de rodilla, elevación escapular, flexión
de cadera en plano sagital y ROM bilateral de hombro. Cada prueba declara sus
landmarks, vista requerida, plano, fórmula, tolerancia y viabilidad con
MediaPipe. Los protocolos adicionales deben agregarse con autorización de uso
y validación clínica antes de habilitar su captura automática.

Las pruebas de rodilla y hombros comparan ambos lados en el mismo fotograma.
El umbral inicial de asimetría es de `4°`; el resultado guardado incluye los
ángulos izquierdo/derecho, la diferencia, el lado alterado y el diagnóstico
lateral. Este umbral debe validarse y ajustarse con el profesional responsable
según la prueba clínica.

En miembro superior se pueden evaluar hombros y escápulas. La captura incluye
la vista seleccionada (`Frente` o `Dorso`) para separar correctamente las
sesiones y facilitar la comparación posterior.

La vista en vivo incorpora plomada central, ejes escapular y pélvico, arcos
angulares y badges laterales. `Congelar fotograma` detiene la imagen visible
para revisar el pico del movimiento, y `Grabar clip` guarda un AVI en
`data/clips/` para revisión posterior. La reproducción con scrubber cuadro a
cuadro queda como siguiente capa sobre ese archivo de video.

La base SQLite se crea automáticamente en `data/karehbio.db`.

El visor Three.js puede abrirse como recurso estático durante el modo web:

```text
http://IP_DEL_PC:8550/assets/model_viewer.html
```

Arranca con un modelo demostrativo y acepta un modelo real desde otra ventana
mediante `window.postMessage({ model_3d: payload })` o llamando
`window.setKarehBioModel(payload)`. El payload esperado es el resultado de
`BiomechanicalModel3D.to_dict()`.

## Alcance clínico

El detector usa `pose_world_landmarks` de MediaPipe para las coordenadas 3D
cuando el modelo las entrega y conserva un fallback normalizado para casos
incompletos. Esto no sustituye una evaluación clínica: el valgo dinámico
depende de la vista, la orientación de la cámara y la calidad de los
landmarks; antes de uso clínico se requiere validación contra un goniómetro o
sistema de referencia.

Para reducir el parpadeo de iluminación LED, la captura usa 25 FPS, obturador
fijo y normalización suave de brillo entre fotogramas. En Windows se solicita
exposición manual a la webcam. Si la cámara ignora esos controles o la lámpara
usa PWM visible, se recomienda una luminaria LED sin flicker o luz continua;
ningún ajuste de software puede eliminar por completo la modulación capturada
por el sensor.
