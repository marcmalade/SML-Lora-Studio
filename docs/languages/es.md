# Seventh Moon Lora Studio

**Un solo nodo para toda tu pila de LoRAs.**

| SML LoRA Library | Añade una LoRA con un clic |
|:---:|:---|
| <img src="../media/v060-sidebar.png" width="285" alt="SML LoRA Library · DC Retro 80s · +"> | Abre **SML LoRA Library** en la barra lateral de ComfyUI. Localiza **DC Retro 80s** por su portada y pulsa **+** a la derecha de la fila. La LoRA se añade a **SML Power LoRA**.<br><br>Pulsa **See** para ver ejemplos. Si hay varios cargadores, selecciona primero el que quieras usar.<br><br>Mantén la misma semilla y desactiva una fila para comparar los resultados. Guarda la combinación en **Presets**. |

- **Busca por imagen.** Combina filtros por modelo base, categoría, origen, favoritos y prompts guardados. Asigna categorías a varias LoRAs a la vez.
- **Recupera los ajustes de una imagen.** Cada ficha admite hasta 15 ejemplos de Civitai o propios. **Prompt & settings** muestra los prompts y parámetros disponibles para la imagen seleccionada. **Tools → Import example metadata** los recupera en segundo plano.
- **Controla la visibilidad NSFW.** El filtro SFW se inicia bloqueado por defecto. Studio usa las clasificaciones explícitas de Civitai y filtra ejemplos individuales. Puedes marcar varias LoRAs como **NSFW**, ocultar más categorías y seguir usando presets si todas sus LoRAs están disponibles y visibles.
- **Llévate tus pilas.** Los presets conservan el orden, las intensidades y los activadores seleccionados. Exporta las fichas, los presets y los medios en caché como ZIP. Copia los pesos por separado y conserva las rutas relativas.

<p align="center">
  <a href="#studio-installation">Instalación</a> · <a href="#studio-newest">Probar las últimas descargas</a> · <a href="#studio-stack">Crear y reordenar una pila</a> · <a href="#studio-presets">Guardar y reutilizar una pila</a> · <a href="#studio-options">Todas las opciones</a> · <a href="#studio-inspiration">Inspiración</a>
</p>
<p align="center">
  <a href="../../README.md">English</a> · <a href="fr.md">Français</a> · <a href="de.md">Deutsch</a> · <a href="zh-CN.md">简体中文</a> · <a href="ja.md">日本語</a> · <a href="ru.md">Русский</a>
</p>

---

<a name="studio-installation"></a>

## Instalación

1. Busca **Seventh Moon Lora Studio** o `seventh-moon-lora-studio` en **ComfyUI Manager** e instala el paquete.
2. Reinicia ComfyUI. Abre **SML LoRA Library** en la barra lateral o busca **SML Power LoRA** en la categoría **Seventh Moon Labs**.

Usa el ZIP para instalar directamente la última versión. La guía también cubre Git y Windows Portable. [ZIP de la última versión](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/latest/download/SeventhMoon-LoRA-Studio.zip) · [Comfy Registry](https://registry.comfy.org/publishers/seventh-moon-labs/nodes/seventh-moon-lora-studio) · [Guía de uso en inglés](../guide.md#installation)

---

<a name="studio-newest"></a>

## Probar las últimas descargas

1. Coloca el archivo en una de las carpetas `loras` configuradas en ComfyUI.
2. Abre **SML LoRA Library** o **+ Add LoRA** y elige **File date · newest first**. Tendrás los archivos recientes arriba sin buscar por nombre ni recorrer la biblioteca. Si falta uno, ejecuta **Tools → Rescan files**.
3. Pulsa una fila para seleccionarla, **+** para añadir el LoRA o **Replace** para sustituirlo. El título y **See** abren la ficha.

Al cambiar el orden, la lista vuelve al principio y muestra la fecha de modificación de cada archivo en el modo de fecha. El navegador recuerda tu elección. Si una copia conserva una fecha anterior, se ordena según esa fecha.

Si no hay resultados, **Clear search and filters** restablece la búsqueda y mantiene ocultas las categorías que elegiste ocultar.

El candado cerrado de **Filters** oculta las categorías marcadas. El ojo abre **Hidden categories**. **NSFW** siempre está marcada. **Lock filter at ComfyUI startup** activa el filtro al iniciar. Puedes guardar y cargar presets si todos sus LoRA están visibles y disponibles. Un solo LoRA oculto o ausente oculta todo el preset, incluso en una fila desactivada.

<p align="center"><img src="../media/v060-filters.png" width="231" alt="Filters · SFW"> <img src="../media/v060-hidden.png" width="430" alt="Hidden categories"></p>

En el selector, abre **View → Tiles** para ver las portadas. Para sustituir una fila, pulsa **Replace** debajo de la portada elegida.

<details>
<summary><strong>Las 11 opciones de ordenación</strong></summary>

<div align="justify">

<p align="justify">Usa la fecha del archivo para encontrar descargas, la fecha de la ficha para volver a una edición y el tamaño para localizar los archivos más pesados.</p>

- **Name · A–Z** y **Name · Z–A** ordenan los nombres visibles en ambos sentidos.
- **File size · largest first** y **File size · smallest first** ordenan por tamaño.
- **File date · newest first** y **File date · oldest first** ordenan por fecha de modificación del archivo.
- **Card updates · newest first** pone arriba las fichas editadas o sincronizadas recientemente.
- **Base model · A–Z / Z–A** · **Category · A–Z / Z–A** — También puedes ordenar por modelo base o categoría en ambos sentidos.

</div>

</details>

---

<a name="studio-stack"></a>

## Crear y reordenar una pila

- **SML Power LoRA (Model Only)** va en la rama `MODEL`, entre el cargador y el sampler o el guider. Cada LoRA tiene una intensidad.
- **SML Power LoRA (Model and CLIP)** recibe `MODEL` y `CLIP` del cargador. Conecta su salida `CLIP` al codificador de texto. Cada LoRA tiene intensidades de modelo y CLIP independientes.

**Cambia el orden y conserva tus ajustes.** Abre **…** en la fila y elige **Move up** o **Move down**. La fila cambia de posición en el orden de aplicación y mantiene las intensidades de **MODEL** y **CLIP**, su estado, su categoría y las palabras de activación seleccionadas.

Agrupa filas con **Stack options → Group by category** y vuelve a la lista plana con **Show application order**. Los grupos plegables cambian la presentación.

### En acción

<p align="center">
  <a href="https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/download/v0.6.0/Seventh-Moon-Lora-Studio-0.6.0-ComfyUI.webm"><img src="../media/v060-comfyui.gif" width="960" alt="Biblioteca y pila de LoRAs en ComfyUI"></a>
</p>

<p align="center"><a href="https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/download/v0.6.0/Seventh-Moon-Lora-Studio-0.6.0-ComfyUI.webm"><strong>Descargar la demo en resolución original</strong></a> · WebM · 33 s · 1868 × 922 · 2.57 MB</p>

Usa **Move down** para mover un LoRA con sus intensidades MODEL y CLIP. Guarda la pila con el nombre *Storm Gate* y recupérala desde **Presets**.

[Changelog](../../CHANGELOG.md)

<details>
<summary><strong>Controles de la pila y palabras de activación</strong></summary>

<div align="justify">

<p align="justify">Compara toda la pila o un solo LoRA y decide qué palabras pasan al flujo.</p>

- **Enabled** activa o desactiva la pila completa. La casilla de fila hace lo mismo con un solo LoRA y conserva sus ajustes.
- **+ Add LoRA** añade un adaptador. Pulsa el nombre de la fila para cambiarlo por otro con sus valores iniciales y conservar el estado de activación.
- La intensidad empieza en la recomendada o en `1`. Admite decimales y valores negativos. `0` omite esa rama. **ⓘ → Apply to stack** vuelve a aplicar la intensidad recomendada al modelo.
- En **ⓘ**, marca los términos de la salida **Selected triggers**. La salida reúne los términos seleccionados de filas activas. Haz clic en un término para copiarlo o usa **Copy selected**.
- **… → Set category** asigna una categoría del flujo y **Remove from stack** quita la fila. **Expand all groups** y **Collapse all groups** abren o cierran todos los grupos.

</div>

</details>

---

Pulsa **See** para ver la ficha. En **Prompt & settings**, elige **Copy prompt** para probar el texto o **Use as default** para guardarlo como predeterminado.

---

<a name="studio-presets"></a>

## Guardar y reutilizar una pila
Con el candado cerrado, puedes guardar y cargar presets si todos sus LoRA están visibles y disponibles. Si falta uno o está oculto, se oculta el preset entero incluso cuando la fila está desactivada.

1. **Guarda una combinación.** En **Stack options → Presets → Save current stack**, ponle un nombre. Conserva los LoRA, el orden, las intensidades, los estados, las palabras seleccionadas y la agrupación. Studio pide confirmación antes de reemplazar un preset con el mismo nombre.
2. **Cárgala en otro flujo.** En la misma instancia de ComfyUI, abre **Presets** en otro nodo SML y elige el nombre. La carga sustituye la pila actual de ese nodo. Usa **×** para borrar un preset.
3. **Llévala a otra instalación.** Usa **SML LoRA Library → Backups → Export ZIP** y en el destino elige **Import backup**. **Export JSON** también incluye los presets y las referencias. Coloca los pesos bajo las mismas rutas relativas de `loras`. Si coincide un nombre, se conserva el preset del destino.

Al guardar un flujo, también se guarda su pila. Elige el nodo Model and CLIP si quieres aplicar las dos ramas.

---

<a name="studio-options"></a>

## Todas las opciones

<details>
<summary><strong>Biblioteca, búsqueda y filtros</strong></summary>

<div align="justify">

<p align="justify">Explora las carpetas y subcarpetas de LoRA desde la barra lateral o el selector.</p>

- **Search LoRAs** busca en los nombres, el archivo, el modelo base, la autoría, la categoría y las etiquetas.
- **Base models** admite varias familias. **Unassigned** muestra fichas sin familia y **Clear** borra la selección. El navegador la recuerda.
- Filtra por categoría, fuente (Local, Private, Civitai o Mixed), favoritos o fichas con prompt positivo o negativo.
- **Expand** abre una ventana más grande. Pulsa el nombre para abrir la ficha o el icono para copiar la ruta relativa. **Rescan files** actualiza el catálogo.

</div>

</details>

---

<details>
<summary><strong>Fichas, favoritos y prompts</strong></summary>

<div align="justify">

<p align="justify">Guarda con cada LoRA los datos que te ayudan a reconocerlo y repetir una prueba.</p>

- **Details** muestra el archivo, el tamaño, la fecha, la versión, las etiquetas, la descripción y las notas disponibles.
- **Edit** cambia el nombre visible, el modelo base, la fuente, la intensidad recomendada, la categoría o las notas privadas. **More fields** contiene nombre original, versión, autoría, descripción, etiquetas y palabras de activación.
- **Automatic** usa la fuente detectada. **Private**, **Civitai** y **Mixed** permiten elegirla. Marcar **Private** excluye la ficha de la búsqueda automática. **↺** restaura el valor importado o predeterminado. Los cambios se guardan automáticamente. **Save now** guarda de inmediato o reintenta.
- **☆ / ★** marca o desmarca un favorito. **Prompts** guarda un prompt positivo y otro negativo que puedes copiar. **Relink missing file** vuelve a vincular un archivo local.

---

</div>

</details>

---

<details>
<summary><strong>Galería y ajustes de cada ejemplo</strong></summary>

<div align="justify">

<p align="justify">Conserva las imágenes, los vídeos y sus parámetros para retomar un experimento.</p>

- Añade o arrastra PNG, JPEG, GIF, WebP, MP4 y WebM. Se muestran hasta 15 ejemplos y se priorizan la portada, tus imágenes y los ejemplos editados. Los archivados siguen en las exportaciones.
- Usa las miniaturas o **←/→** para navegar, **+/−** o Ctrl/Cmd y la rueda para acercar, **0** para ajustar y doble clic para ampliar.
- **Load full size** abre el original de Civitai. **Play video** y **Expand video** reproducen y amplían los clips MP4 o WebM importados.
- **Prompt & settings** edita prompts y parámetros como texto o JSON. Copia el prompt o usa **Use as default**. **Example actions** permite elegir portada, reordenar, añadir leyendas, sustituir un ejemplo local o retirarlo.

---

<p align="center">
  <img src="../media/v060-metadata.png" width="480" alt="Prompt &amp; settings">
</p>

</div>

</details>

---

<details>
<summary><strong>Búsqueda automática y manual en Civitai</strong></summary>

<div align="justify">

<p align="justify">La biblioteca y las pilas funcionan sin cuenta. La sincronización conserva tus ediciones locales.</p>

- **Auto Civitai lookup** viene activado y busca por SHA-256 los archivos aptos que aún no están vinculados.
- **Look up by SHA-256** consulta un solo archivo. **Link manually** acepta la URL del modelo, la URL de una versión o su ID.
- **Refresh** actualiza una versión vinculada. **Download examples for offline use** guarda en caché los ejemplos visibles. **Open on Civitai** abre la fuente y **Cancel sync** cancela la tarea.

</div>

</details>

---

<details>
<summary><strong>Copias de seguridad y herramientas</strong></summary>

<div align="justify">

<p align="justify">Usa ZIP para llevarte el catálogo con el contenido multimedia almacenado, o JSON para una copia más pequeña.</p>

- **Export ZIP** guarda fichas, presets, portadas, orden y ejemplos en caché. Los pesos LoRA permanecen en las carpetas de modelos.
- **Export JSON** guarda el catálogo, los presets y las referencias. **Import backup** combina las fichas por ID o ruta relativa y respeta las ediciones locales y los presets homónimos del destino.
- El ZIP deja de exportarse si falta el original de un ejemplo personal visible. Al importar un ZIP antiguo incompleto, Studio indica qué ejemplos omitió e importa el contenido disponible.
- Vuelve a añadir el mismo archivo original para recuperar el ejemplo con su pie de foto y la selección de portada.
- **Tools → About** muestra el logotipo de Seventh Moon Labs y una breve descripción.

Studio guarda el catálogo, los presets, los medios y las preferencias de visibilidad en `ComfyUI/user/seventh-moon-lora-studio/` por defecto, aparte del nodo de `custom_nodes`. Detén ComfyUI y haz una copia de esa carpeta de usuario antes de actualizar. El navegador recuerda el orden y el tamaño de las miniaturas.

<p align="center">
  <img src="../media/v060-backups.png" width="450" alt="Exportar ZIP o JSON e importar una copia desde la biblioteca.">
</p>

</div>

</details>

---

<a name="studio-inspiration"></a>

## Inspiración

El **Power Lora Loader** de rgthree era mi herramienta habitual. Su pila compacta, sus controles por fila y las intensidades independientes de modelo y CLIP marcaron mi forma de trabajar. Creé Studio para tener a mano las últimas descargas y conservar los prompts, las portadas y los ejemplos de mis combinaciones favoritas.

Así nació una biblioteca visual con dos cargadores, grupos plegables, palabras de activación seleccionadas y presets que puedes llevar a otra instalación de ComfyUI.

[Power Lora Loader · rgthree](https://github.com/rgthree/rgthree-comfy#power-lora-loader)

---

<a name="studio-credits"></a>

## Créditos de la demo

[DC Ancient Futurism Style 1](https://civitai.com/models/2384168?modelVersionId=3240267), [DC Obsidian Monochrome](https://civitai.com/models/2411024?modelVersionId=3336109), [DC Vast Expanse](https://civitai.com/models/2871922?modelVersionId=3244890)

Los LoRA de la demo son descargas gratuitas creadas por **[dkpc69](https://civitai.com/user/dkpc69)** en Civitai.

- [DC Weirdcore Arthouse Folklore Fantasy](https://civitai.com/models/3039756) y [DC Sci-Fi Grunge](https://civitai.com/models/3053219) · LoRA de la demo de la pila.
- [DC Organic Mechanical](https://civitai.com/models/3077304?modelVersionId=3507407) · LoRA de la galería de vídeo. El clip importado en la galería es de [yajukun](https://civitai.com/user/yajukun).
- [DC 1980's Sword and Sorcery Movie](https://civitai.com/models/2395594?modelVersionId=3452387) · LoRA de la galería y el editor de prompts.

## Enlaces del proyecto

[Guía de uso en inglés](../guide.md) · [Notas de la última versión](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/latest) · [Informar de un problema](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/issues) · [Licencia MIT](../../LICENSE)

**Seventh Moon Labs**
