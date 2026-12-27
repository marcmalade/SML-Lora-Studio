# Seventh Moon Lora Studio

**Пробуйте свежие LoRA, меняйте порядок в стеке и сохраняйте удачные сочетания.** Seventh Moon Lora Studio добавляет в ComfyUI визуальную библиотеку, редактируемые карточки и два загрузчика. Режим **File date · newest first** поднимает недавние загрузки в начало списка.

**0.6.0** · Выделите диапазон с помощью Shift и щелчка и назначьте категории через **Categories**. **View → List** скрывает миниатюры. **Tools → Import example metadata** загружает доступные промпты и настройки из Civitai в фоновом режиме. Откройте замок для доступа к **Backups**. При обновлении сохраните папку пользователя ComfyUI.

<p align="center">
  <img src="../media/v060-tiles.png" width="850" alt="LoRA Library · Krea 2">
</p>

<p align="center">
  <a href="#studio-installation">Установка</a> · <a href="#studio-newest">Как попробовать свежие загрузки</a> · <a href="#studio-stack">Сборка и перестановка стека</a> · <a href="#studio-presets">Сохранение и перенос стека</a> · <a href="#studio-options">Все параметры</a> · <a href="#studio-inspiration">История проекта</a>
</p>
<p align="center">
  <a href="../../README.md">English</a> · <a href="fr.md">Français</a> · <a href="de.md">Deutsch</a> · <a href="zh-CN.md">简体中文</a> · <a href="ja.md">日本語</a> · <a href="es.md">Español</a>
</p>

---

<a name="studio-installation"></a>

## Установка

1. Найдите **Seventh Moon Lora Studio** или `seventh-moon-lora-studio` в **ComfyUI Manager** и установите пакет.
2. Перезапустите ComfyUI. Откройте **SML LoRA Library** в боковой панели или найдите **SML Power LoRA** в категории **Seventh Moon Labs**.

Для прямой установки последней версии используйте ZIP релиза. В руководстве также описаны Git и Windows Portable. [ZIP последней версии](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/latest/download/SeventhMoon-LoRA-Studio.zip) · [Comfy Registry](https://registry.comfy.org/publishers/seventh-moon-labs/nodes/seventh-moon-lora-studio) · [Руководство на английском](../guide.md#installation)

---

<a name="studio-newest"></a>

## Как попробовать свежие загрузки

1. Поместите файл в одну из настроенных в ComfyUI папок `loras`.
2. Откройте **SML LoRA Library** или **+ Add LoRA** и выберите **File date · newest first**. Свежие файлы окажутся наверху, и их можно попробовать сразу. Если файла нет в списке, выполните **Tools → Rescan files**.
3. Щёлкните по строке для выделения, нажмите **+** для добавления или **Replace** для замены LoRA. Заголовок и **See** открывают карточку.

После смены сортировки список возвращается к началу. Режим по дате показывает время изменения файла, а браузер помнит выбор для библиотеки и окна выбора. Если копирование сохранило старую метку времени, сортировка учитывает её.

<p align="center">
  <img src="../media/v060-sidebar.png" width="343" alt="SML LoRA Library · Krea 2">
  <img src="../media/v060-loader.png" width="420" alt="SML Power LoRA (Model and CLIP)">
</p>

Если результатов нет, **Clear search and filters** сбросит поиск и фильтры. Скрытые категории останутся скрытыми.

Закрытый замок в **Filters** скрывает отмеченные категории. Значок глаза открывает **Hidden categories**. Категория **NSFW** отмечена всегда. **Lock filter at ComfyUI startup** включает фильтр при запуске. Можно сохранять и загружать пресеты, если все LoRA видимы и доступны. Скрытая или отсутствующая LoRA скрывает весь пресет даже в отключённой строке.

<p align="center"><img src="../media/v060-filters.png" width="231" alt="Filters · SFW"> <img src="../media/v060-hidden.png" width="430" alt="Hidden categories"></p>

Откройте **View → Tiles** для просмотра обложек. При замене строки нажмите **Replace** под нужной обложкой.

<p align="center"><img src="../media/v060-sort.png" width="212" alt="View · File date"> <img src="../media/v060-replace.png" width="610" alt="Replace LoRA"></p>

<details>
<summary><strong>Все 11 вариантов сортировки</strong></summary>

<div align="justify">

<p align="justify">Используйте дату файла для новых загрузок, дату карточки для недавних правок или размер файла для поиска самых тяжёлых адаптеров.</p>

- **Name · A–Z** и **Name · Z–A** сортируют отображаемые имена в обоих направлениях.
- **File size · largest first** и **File size · smallest first** сортируют файлы по размеру.
- **File date · newest first** и **File date · oldest first** сортируют файлы по дате изменения.
- **Card updates · newest first** поднимает недавно изменённые или синхронизированные карточки.
- **Base model · A–Z / Z–A** · **Category · A–Z / Z–A** — Можно также сортировать по базовой модели или категории в обоих направлениях.

</div>

</details>

---

<a name="studio-stack"></a>

## Сборка и перестановка стека

- **SML Power LoRA (Model Only)** включается в ветвь `MODEL` между загрузчиком модели и сэмплером или guider. Для каждой LoRA задаётся одна сила.
- **SML Power LoRA (Model and CLIP)** принимает `MODEL` и `CLIP`. Подключите выход `CLIP` к кодировщику текста. Сила применения к модели и CLIP регулируется отдельно для каждой LoRA.

**Переставляйте LoRA с сохранением настроек.** Откройте меню строки **…** и нажмите **Move up** или **Move down**. Порядок применения изменится, а значения **MODEL** и **CLIP**, состояние, категория и выбранные триггеры останутся при своих строках.

Используйте **Stack options → Group by category** для сворачиваемых групп или **Show application order** для общего списка в порядке применения. Группировка влияет на отображение.

### Демонстрация

<p align="center">
  <a href="https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/download/v0.6.0/Seventh-Moon-Lora-Studio-0.6.0-ComfyUI.webm"><img src="../media/v060-comfyui.gif" width="960" alt="Добавление, перемещение и замена LoRA в ComfyUI"></a>
</p>

<p align="center"><a href="https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/download/v0.6.0/Seventh-Moon-Lora-Studio-0.6.0-ComfyUI.webm"><strong>Скачать демо в исходном разрешении</strong></a> · WebM · 33 s · 1868 × 922 · 2.57 MB</p>

Команда **Move down** переносит LoRA вместе со значениями MODEL и CLIP. Сохраните стек как *Storm Gate* и загрузите его через **Presets**.

<p align="center">
  <img src="../media/v060-node.png" width="610" alt="SML Power LoRA · MODEL / CLIP">
</p>

[Changelog](../../CHANGELOG.md)

<details>
<summary><strong>Управление стеком и триггерами</strong></summary>

<div align="justify">

<p align="justify">Сравнивайте весь стек или один адаптер и выбирайте, какие слова передать дальше по схеме.</p>

- **Enabled** переключает стек целиком, а флажок в строке — отдельную LoRA с сохранением её настроек.
- **+ Add LoRA** добавляет адаптер. Нажмите имя строки для замены LoRA. Новый адаптер получает свои стартовые значения, состояние включения сохраняется.
- Сила начинается с рекомендованной или с `1`. Доступны дробные и отрицательные значения. `0` исключает ветвь из применения. **ⓘ → Apply to stack** возвращает рекомендованную силу для модели.
- В **ⓘ** отметьте слова для выхода **Selected triggers**. Он объединяет отмеченные слова из включённых строк. Нажатие на слово копирует его, а **Copy selected** копирует выбранные слова.
- Меню **…** включает **Set category** для категории в схеме и **Remove from stack** для удаления строки. **Expand all groups** и **Collapse all groups** разворачивают и сворачивают все группы.

</div>

</details>

---

Откройте карточку кнопкой **See**. В разделе **Prompt & settings** выберите **Copy prompt** для разовой пробы или **Use as default**, чтобы сохранить промпт по умолчанию.

<p align="center">
  <img src="../media/v060-card.png" width="810" alt="Карточка и примеры">
</p>

---

<a name="studio-presets"></a>

## Сохранение и перенос стека
При закрытом замке можно сохранять и загружать пресеты со всеми видимыми и доступными LoRA. Скрытая или отсутствующая LoRA скрывает весь пресет даже в выключенной строке.

1. **Сохраните сочетание.** Выберите **Stack options → Presets → Save current stack** и задайте имя. В пресет входят LoRA, порядок, силы, состояния, триггеры и группировка. Studio запросит подтверждение перед заменой одноимённого пресета.
2. **Загрузите в другой схеме.** В той же установке ComfyUI откройте **Presets** в другом узле SML и выберите имя. Это заменит стек этого узла. Кнопка **×** удаляет пресет.
3. **Перенесите в другую установку.** Выберите **SML LoRA Library → Backups → Export ZIP**, а на новом месте — **Import backup**. **Export JSON** тоже переносит пресеты и ссылки. Разместите файлы весов по тем же относительным путям в `loras`. Если имена пресетов совпадают, сохраняется пресет из целевой библиотеки.

<p align="center">
  <img src="../media/v060-saved.png" width="425" alt="Сохранение и загрузка стека">
</p>

Сохранённая схема также содержит свой стек. Для применения к обеим ветвям используйте узел Model and CLIP.

---

<a name="studio-options"></a>

## Все параметры

<details>
<summary><strong>Библиотека, поиск и фильтры</strong></summary>

<div align="justify">

<p align="justify">Просматривайте папки и подпапки LoRA из боковой панели или окна выбора.</p>

- **Search LoRAs** ищет по отображаемому и исходному именам, имени файла, базовой модели, автору, категории и тегам.
- В **Base models** можно выбрать несколько семейств. **Unassigned** показывает карточки без семейства, **Clear** снимает выбор. Браузер запоминает выбранные семейства.
- Фильтруйте по категориям, источнику (Local, Private, Civitai или Mixed), избранному и наличию позитивного или негативного промпта.
- **Expand** открывает библиотеку в большом окне. Имя открывает карточку, значок копирования сохраняет относительное имя файла. **Rescan files** обновляет каталог.

</div>

</details>

---

<details>
<summary><strong>Карточки, избранное и промпты</strong></summary>

<div align="justify">

<p align="justify">Храните вместе с LoRA примеры и данные, по которым её легко узнать и использовать снова.</p>

- **Details** показывает файл, размер, дату изменения, версию, теги, описание и заметки, если они есть.
- В **Edit** можно изменить отображаемое имя, базовую модель, источник, рекомендованную силу, категорию и личные заметки. В **More fields** доступны исходное имя, версия, автор, описание, теги и триггеры.
- **Automatic** использует обнаруженный источник. **Private**, **Civitai** и **Mixed** выбираются вручную. Явно отмеченные **Private** карточки исключаются из автопоиска. **↺** возвращает импортированное значение или значение по умолчанию. Изменения сохраняются автоматически, **Save now** сохраняет сразу или повторяет попытку.
- **☆ / ★** переключает избранное. В **Prompts** сохраните и копируйте позитивный и негативный промпты по умолчанию. **Relink missing file** снова связывает карточку с локальным файлом.

---

</div>

</details>

---

<details>
<summary><strong>Галерея и параметры примеров</strong></summary>

<div align="justify">

<p align="justify">Сохраняйте изображения, ролики, промпты и настройки удачных экспериментов.</p>

- Добавляйте или перетаскивайте PNG, JPEG, GIF, WebP, MP4 и WebM. Галерея показывает до 15 примеров, отдавая приоритет обложке, личным и отредактированным примерам. Архив остаётся в экспорте.
- Листайте миниатюрами или **←/→**. Масштабируйте клавишами **+/−** или Ctrl/Cmd с колесом, используйте **0** для подгонки и двойной щелчок для увеличения.
- **Load full size** загружает оригинальное изображение с Civitai. **Play video** и **Expand video** воспроизводят и увеличивают импортированные MP4 или WebM.
- В **Prompt & settings** редактируйте промпты и настройки как текст или JSON. Скопируйте промпт или выберите **Use as default**. **Example actions** меняет обложку, порядок, подпись, заменяет локальный пример или удаляет пример.

---

<p align="center">
  <img src="../media/v060-metadata.png" width="480" alt="Prompt &amp; settings">
</p>

</div>

</details>

---

<details>
<summary><strong>Автоматический и ручной поиск Civitai</strong></summary>

<div align="justify">

<p align="justify">Библиотека и стеки работают без аккаунта. Синхронизация сохраняет локальные правки.</p>

- **Auto Civitai lookup** включён по умолчанию и ищет подходящие непривязанные файлы по SHA-256 в фоне.
- **Look up by SHA-256** ищет один файл. **Link manually** принимает ссылку на модель, ссылку на версию или её идентификатор.
- **Refresh** обновляет привязанную версию. **Download examples for offline use** кэширует видимые примеры. **Open on Civitai** открывает источник, а **Cancel sync** отменяет текущую синхронизацию.

</div>

</details>

---

<details>
<summary><strong>Резервные копии и инструменты библиотеки</strong></summary>

<div align="justify">

<p align="justify">ZIP переносит каталог с кэшем медиафайлов. JSON подходит для небольшой копии каталога и ссылок.</p>

- **Export ZIP** сохраняет карточки, пресеты, обложки, порядок и кэш примеров. Файлы весов остаются в папках моделей.
- **Export JSON** включает каталог, пресеты и ссылки на медиа. **Import backup** объединяет карточки по идентификатору или относительному пути и сохраняет локальные правки и одноимённые пресеты.
- Если у видимого личного примера отсутствует оригинал, экспорт ZIP останавливается. При импорте неполного старого ZIP Studio сообщает о пропущенных примерах и загружает доступные данные.
- Добавьте тот же исходный файл ещё раз, чтобы восстановить пример, его подпись и выбор обложки.
- **Tools → About** показывает логотип Seventh Moon Labs и описание Studio.

<p align="center">
  <img src="../media/v060-backups.png" width="450" alt="Экспорт ZIP или JSON и импорт резервной копии в библиотеке.">
</p>

</div>

</details>

---

<a name="studio-inspiration"></a>

## История проекта

**Power Lora Loader** от rgthree был моим основным инструментом. Компактный стек, управление каждой строкой и раздельные силы модели и CLIP стали частью моего рабочего процесса. Я создал Studio, чтобы быстро находить свежие загрузки и сохранять промпты, обложки и примеры удачных сочетаний.

Так появилась визуальная библиотека с двумя загрузчиками, сворачиваемыми группами, выбором триггеров и пресетами, которые можно перенести в другую установку ComfyUI.

[Power Lora Loader · rgthree](https://github.com/rgthree/rgthree-comfy#power-lora-loader)

---

<a name="studio-credits"></a>

## Авторы материалов демонстрации

[DC Ancient Futurism Style 1](https://civitai.com/models/2384168?modelVersionId=3240267), [DC Obsidian Monochrome](https://civitai.com/models/2411024?modelVersionId=3336109), [DC Vast Expanse](https://civitai.com/models/2871922?modelVersionId=3244890)

Показанные LoRA созданы **[dkpc69](https://civitai.com/user/dkpc69)** и доступны бесплатно на Civitai.

- [DC Weirdcore Arthouse Folklore Fantasy](https://civitai.com/models/3039756) и [DC Sci-Fi Grunge](https://civitai.com/models/3053219) · LoRA в демонстрации стека.
- [DC Organic Mechanical](https://civitai.com/models/3077304?modelVersionId=3507407) · LoRA в видеогалерее. Импортированный ролик в галерее создал [yajukun](https://civitai.com/user/yajukun).
- [DC 1980's Sword and Sorcery Movie](https://civitai.com/models/2395594?modelVersionId=3452387) · LoRA в галерее и редакторе промптов.

## Ссылки проекта

[Руководство на английском](../guide.md) · [Примечания к последней версии](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/latest) · [Сообщить о проблеме](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/issues) · [Лицензия MIT](../../LICENSE)

**Seventh Moon Labs**
