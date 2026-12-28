"use strict";

// The page in English or Spanish. Code and data stay in English: t() translates
// a sentence written in English, with {name} placeholders, and tv() translates a
// stored value such as a genre or a status. Anything not listed stays as it is,
// so a book title is never changed.

const LANGUAGE_KEY = "language";

function chosenLanguage() {
  try {
    const saved = localStorage.getItem(LANGUAGE_KEY);
    if (saved === "en" || saved === "es") return saved;
  } catch (error) {
    // Without storage, the browser's language decides.
  }
  return (navigator.language || "en").toLowerCase().startsWith("es") ? "es" : "en";
}

const LANG = chosenLanguage();
document.documentElement.lang = LANG;

function saveLanguage(language) {
  try {
    localStorage.setItem(LANGUAGE_KEY, language);
  } catch (error) {
    // The choice then lasts only until the page reloads.
  }
}

const locale = () => (LANG === "es" ? "es-ES" : "en-GB");

// Sentences of the interface, by their English text.
const ES = {
  // Top bar and pages
  "Book Tracker, go to the dashboard": "Book Tracker, ir al panel",
  "Sections": "Secciones",
  "Dashboard": "Panel",
  "Library": "Biblioteca",
  "Sagas": "Sagas",
  "Sync Kobo": "Sincronizar Kobo",
  "Add book": "Añadir libro",
  "Switch to dark mode": "Cambiar a modo oscuro",
  "Switch to light mode": "Cambiar a modo claro",
  "Settings": "Ajustes",
  "Language": "Idioma",
  "Switch to Spanish": "Cambiar a español",
  "Switch to English": "Cambiar a inglés",
  "Every book you have read, are reading or want to read.": "Todos los libros que has leído, estás leyendo o quieres leer.",
  "Your reading at a glance.": "Tus lecturas de un vistazo.",
  "Filter by status": "Filtrar por estado",
  "Filter by title, author or saga": "Filtrar por título, autor o saga",
  "Sort books": "Ordenar libros",
  "Author": "Autor",
  "Recently added": "Añadidos recientemente",
  "Recently finished": "Terminados recientemente",
  "Title": "Título",
  "Select all": "Seleccionar todo",
  "Selected books": "Libros seleccionados",
  "Change status": "Cambiar estado",
  "Delete": "Borrar",
  "Clear selection": "Quitar selección",
  "Add chart": "Añadir gráfico",
  "Filters": "Filtros",
  "Finished in": "Terminado en",
  "Status": "Estado",
  "Type": "Tipo",
  "Genre": "Género",
  "Country": "País",
  "Expand all": "Desplegar todas",
  "Collapse all": "Plegar todas",
  "No sagas yet. Open a book and fill in its saga, or press Detect saga, and it will appear here.": "Aún no hay sagas. Abre un libro y rellena su saga, o pulsa Detectar saga, y aparecerá aquí.",
  "Close": "Cerrar",
  "Cancel": "Cancelar",
  "OK": "Aceptar",
  "Request failed": "La petición falló",

  // Settings
  "Appearance": "Apariencia",
  "Theme": "Tema",
  "Same as this computer": "Igual que este ordenador",
  "Dark": "Oscuro",
  "Light": "Claro",
  "Saved in this browser only. The sun and moon button in the top bar switches it too.": "Se guarda solo en este navegador. El botón del sol y la luna de la barra superior también lo cambia.",
  "Saved in this browser only. The language button in the top bar switches it too.": "Se guarda solo en este navegador. El botón de idioma de la barra superior también lo cambia.",
  "Book catalogs": "Catálogos de libros",
  "Where Search looks for a book's details. Fewer catalogs means fewer requests and faster answers.": "Dónde busca Buscar los datos de un libro. Menos catálogos significa menos peticiones y respuestas más rápidas.",
  "Search language": "Idioma de búsqueda",
  "Asks for editions in this language. Spain's ISBN agency is only asked for Spanish or any language.": "Pide ediciones en este idioma. La Agencia del ISBN solo se consulta para español o cualquier idioma.",
  "Open Library": "Open Library",
  "Always used. Free, no key needed.": "Siempre se usa. Gratis, sin clave.",
  "Spain's ISBN agency": "Agencia Española del ISBN",
  "Books published in Spain, every edition, with its publisher. Free, no key needed.": "Libros publicados en España, cada edición con su editorial. Gratis, sin clave.",
  "Google Books": "Google Books",
  "How to get a Google Books key": "Cómo conseguir una clave de Google Books",
  "How do I get a key?": "¿Cómo consigo una clave?",
  "Paste your API key": "Pega tu clave de API",
  "Google Books API key": "Clave de API de Google Books",
  "Save key": "Guardar clave",
  "Remove": "Quitar",
  "Any language": "Cualquier idioma",
  "Used in searches. Your key ending in …{end} is saved. Paste a new one to replace it.": "Se usa en las búsquedas. Tu clave que termina en …{end} está guardada. Pega otra para sustituirla.",
  "Optional. Needs your own free key. Good for covers and for editions Open Library misses.": "Opcional. Necesita tu propia clave gratuita. Útil para portadas y ediciones que Open Library no tiene.",
  "Paste a key first.": "Pega primero una clave.",
  "Google Books key saved. Searches will use it from now on.": "Clave de Google Books guardada. Las búsquedas la usarán a partir de ahora.",
  "Remove your Google Books key?": "¿Quitar tu clave de Google Books?",
  "Searches will stop using Google Books. You can paste a key again at any time.": "Las búsquedas dejarán de usar Google Books. Puedes volver a pegar una clave cuando quieras.",
  "Remove key": "Quitar clave",
  "Google Books key removed.": "Clave de Google Books quitada.",
  "Search language saved.": "Idioma de búsqueda guardado.",
  "Catalogs saved.": "Catálogos guardados.",
  "That doesn't look like a Google API key. Copy it again from the Google Cloud console.": "No parece una clave de API de Google. Cópiala de nuevo desde la consola de Google Cloud.",

  // Book form
  "Search by title, author or ISBN": "Busca por título, autor o ISBN",
  "Search the catalog": "Buscar en el catálogo",
  "Search": "Buscar",
  "Edit book": "Editar libro",
  "Pages": "Páginas",
  "Not set": "Sin indicar",
  "Saga": "Saga",
  "Number in saga": "Número en la saga",
  "Detect saga": "Detectar saga",
  "Author's country": "País del autor",
  "Author won a Nobel Prize": "El autor ganó un Premio Nobel",
  "Publication year": "Año de publicación",
  "Rating (1 to 5, like 4.2)": "Valoración (de 1 a 5, como 4,2)",
  "How it came to me": "Cómo me llegó",
  "Who or where it came from": "Quién o de dónde vino",
  "Times I've read it": "Veces que lo he leído",
  "Add a reading": "Añadir una lectura",
  "Most relevant phrase": "Frase más relevante",
  "Notes": "Notas",
  "Get a synopsis": "Traer sinopsis",
  "Looking for a synopsis…": "Buscando una sinopsis…",
  "No synopsis found for this book. You can write one yourself.": "No se encontró sinopsis para este libro. Puedes escribirla tú.",
  "Synopsis from {source} added to the notes. Check it before saving.": "Sinopsis de {source} añadida a las notas. Revísala antes de guardar.",
  "Synopsis from {source} saved in the notes.": "Sinopsis de {source} guardada en las notas.",
  "This book has notes now, so the synopsis wasn't added.": "Este libro ya tiene notas, así que no se añadió la sinopsis.",
  "{error}. You can write one yourself.": "{error}. Puedes escribirla tú.",
  "No notes yet. A synopsis can help you remember what it's about.": "Aún no hay notas. Una sinopsis te ayudará a recordar de qué trata.",
  "Save": "Guardar",
  "Started": "Empezado",
  "Finished": "Terminado",
  "Place": "Lugar",
  "Format": "Formato",
  "Remove this reading": "Quitar esta lectura",
  "Searching…": "Buscando…",
  "Click the matching book to fill in its details.": "Pulsa el libro que coincida para rellenar sus datos.",
  "Nothing found. You can fill in the details below.": "No se encontró nada. Puedes rellenar los datos abajo.",
  "{error}. You can fill in the details below.": "{error}. Puedes rellenar los datos abajo.",
  "Getting the edition's details…": "Obteniendo los datos de la edición…",
  "Couldn't get the number of pages for this edition. You can add it yourself.": "No se pudo obtener el número de páginas de esta edición. Puedes añadirlo tú.",
  "“{title}” is already in your library ({status}). Saving adds it a second time.": "“{title}” ya está en tu biblioteca ({status}). Al guardar se añadirá otra vez.",
  "Marked as Read without a finish date, so it won't appear in charts by month or year.": "Marcado como Leído sin fecha de fin, así que no aparecerá en los gráficos por mes o año.",
  "Add a title first.": "Añade primero un título.",
  "Looking for a saga…": "Buscando una saga…",
  "No saga found for this title. You can type it in.": "No se encontró ninguna saga para este título. Puedes escribirla.",
  "Found: {saga}, book {number}. Check it before saving.": "Encontrado: {saga}, libro {number}. Compruébalo antes de guardar.",
  "Found the saga {saga}. Its number wasn't found, so add it yourself.": "Encontrada la saga {saga}. No se encontró su número, así que añádelo tú.",
  "{error}. You can type the saga in.": "{error}. Puedes escribir la saga.",
  "Looking up {name}…": "Buscando a {name}…",
  "Couldn't find details for {name}. You can add them yourself.": "No se encontraron datos de {name}. Puedes añadirlos tú.",
  "Changes saved.": "Cambios guardados.",
  "Added “{title}”.": "Añadido “{title}”.",
  "Deleted “{title}”.": "Borrado “{title}”.",
  "Google Books refused your key. Check it in Settings.": "Google Books rechazó tu clave. Revísala en Ajustes.",
  "Open Library couldn't be reached.": "No se pudo conectar con Open Library.",
  "Google Books couldn't be reached.": "No se pudo conectar con Google Books.",
  "Spain's ISBN agency couldn't be reached.": "No se pudo conectar con la Agencia del ISBN.",
  "The online catalog could not be reached": "No se pudo conectar con el catálogo en línea",
  "A title is required": "El título es obligatorio",
  "A finish date is before its start date": "Una fecha de fin es anterior a su fecha de inicio",
  "The rating must be between 1 and 5": "La valoración debe estar entre 1 y 5",
  "The rating can have at most one decimal, like 4.2": "La valoración puede tener como mucho un decimal, como 4,2",
  "The publication year can't be in the future": "El año de publicación no puede estar en el futuro",
  "Something went wrong on the server": "Algo falló en el servidor",

  // Form messages and pickers
  "This is needed.": "Este campo es obligatorio.",
  "Enter a number.": "Escribe un número.",
  "Not before {date}.": "No antes del {date}.",
  "At least {n}.": "Como mínimo {n}.",
  "Not after {date}.": "No después del {date}.",
  "At most {n}.": "Como máximo {n}.",
  "Use a whole number.": "Usa un número entero.",
  "Use steps of {step}, like 4.2.": "Usa pasos de {step}, como 4,2.",
  "Check this value.": "Revisa este valor.",
  "Search…": "Buscar…",
  "Search {name}": "Buscar {name}",
  "options": "opciones",
  "No matches": "Sin coincidencias",
  "Pick a date": "Elige una fecha",
  "Type a date": "Escribe una fecha",
  "Choose a date": "Elige una fecha",
  "Previous year": "Año anterior",
  "Previous month": "Mes anterior",
  "Next month": "Mes siguiente",
  "Next year": "Año siguiente",
  "Clear": "Borrar",
  "Today": "Hoy",
  "Use the form YYYY-MM-DD, like 2026-03-14.": "Usa el formato AAAA-MM-DD, como 2026-03-14.",
  "The earliest date allowed is {date}.": "La fecha más temprana permitida es el {date}.",
  "The latest date allowed is {date}.": "La fecha más tardía permitida es el {date}.",
  "Mo Tu We Th Fr Sa Su": "Lu Ma Mi Ju Vi Sá Do",

  // Library
  "{n} book · {pages} pages": "{n} libro · {pages} páginas",
  "{n} books · {pages} pages": "{n} libros · {pages} páginas",
  "No books match this view.": "Ningún libro coincide con esta vista.",
  "Your library is empty. Add your first book to get started.": "Tu biblioteca está vacía. Añade tu primer libro para empezar.",
  "{n} selected": "{n} seleccionados",
  "and {n} more": "y {n} más",
  "Delete {n} books?": "¿Borrar {n} libros?",
  "Delete this book?": "¿Borrar este libro?",
  "These books and their readings will be removed. This can't be undone.": "Se borrarán estos libros y sus lecturas. No se puede deshacer.",
  "“{title}” and its readings will be removed. This can't be undone.": "Se borrará “{title}” y sus lecturas. No se puede deshacer.",
  "Delete {n} books": "Borrar {n} libros",
  "Delete book": "Borrar libro",
  "Deleted 1 book.": "Borrado 1 libro.",
  "Deleted {n} books.": "Borrados {n} libros.",
  "Fills in the finish date of each book's unfinished reading, or adds a reading to books with none. Leave it empty to change only the status, but books without a finish date don't appear in charts by month or year.": "Rellena la fecha de fin de la lectura sin terminar de cada libro, o añade una lectura a los que no tienen ninguna. Déjala vacía para cambiar solo el estado, pero los libros sin fecha de fin no aparecen en los gráficos por mes o año.",
  "Books without an unfinished reading get one starting today.": "Los libros sin una lectura en curso empiezan una hoy.",
  "Start and finish dates are kept, as a record of past readings.": "Las fechas de inicio y fin se conservan, como registro de lecturas pasadas.",
  "Change status of 1 book": "Cambiar el estado de 1 libro",
  "Change status of {n} books": "Cambiar el estado de {n} libros",
  "1 already has this status and won't change.": "1 ya tiene este estado y no cambiará.",
  "{n} already have this status and won't change.": "{n} ya tienen este estado y no cambiarán.",
  "Choose the new status first.": "Elige primero el nuevo estado.",
  "Marked {n} as {status}.": "Marcados {n} como {status}.",
  "Marked {n} as {status}, {kept} already had it.": "Marcados {n} como {status}, {kept} ya lo tenían.",
  "To review": "Por revisar",
  "All": "Todos",
  "Nobel Prize": "Premio Nobel",
  "Nobel Prize winner": "Ganador del Premio Nobel",
  "{n} pages": "{n} páginas",
  "1 page": "1 página",
  "Status of {title}": "Estado de {title}",
  "Select {title}": "Seleccionar {title}",
  "{kind} from {who}": "{kind} de {who}",
  "From {who}": "De {who}",
  "Read {n} times, last on {date}": "Leído {n} veces, la última el {date}",
  "Finished {date}": "Terminado el {date}",
  "New status": "Nuevo estado",
  "Finish date for all of them": "Fecha de fin para todos",
  "Leave these out and apply to the rest": "Dejar estos fuera y aplicar al resto",
  "Apply": "Aplicar",

  // Book page
  "Started {date}, not finished": "Empezado el {date}, sin terminar",
  "No dates": "Sin fechas",
  "1 day": "1 día",
  "{n} days": "{n} días",
  "Rated {rating} out of 5": "Valorado con {rating} de 5",
  "This book isn't in your library any more.": "Este libro ya no está en tu biblioteca.",
  "{saga} · Book {number}": "{saga} · Libro {number}",
  "Published": "Publicado",
  "Yes": "Sí",
  "No": "No",
  "ISBN": "ISBN",
  "No readings yet. Use Edit to add when you started and finished it.": "Aún no hay lecturas. Usa Editar para añadir cuándo lo empezaste y terminaste.",
  "Edit": "Editar",
  "Delete this book": "Borrar este libro",
  "by {author}": "de {author}",
  "Read {n} times": "Leído {n} veces",
  "No details yet. Use Edit to add them.": "Aún no hay datos. Usa Editar para añadirlos.",
  "Readings · {n}": "Lecturas · {n}",
  "Readings": "Lecturas",

  // Kobo
  "New books": "Libros nuevos",
  "Status changes": "Cambios de estado",
  "Your library already matches your Kobo.": "Tu biblioteca ya coincide con tu Kobo.",
  "{n} already up to date. Nothing is saved until you press Apply selected.": "{n} ya al día. No se guarda nada hasta que pulses Aplicar seleccionados.",
  "Added {added} and updated {updated}.": "Añadidos {added} y actualizados {updated}.",
  "Select none": "No seleccionar ninguno",
  "Apply selected": "Aplicar seleccionados",

  // Sagas
  "1 saga · {finished} finished": "1 saga · {finished} terminadas",
  "{n} sagas · {finished} finished": "{n} sagas · {finished} terminadas",
  "Refresh": "Actualizar",
  "Looking up this saga's other books…": "Buscando los otros libros de esta saga…",
  "Couldn't reach Wikidata: {error}. ": "No se pudo conectar con Wikidata: {error}. ",
  "Wikidata doesn't list this saga's books yet, so only yours are shown. ": "Wikidata aún no lista los libros de esta saga, así que solo se muestran los tuyos. ",
  "Missing books from Wikidata, checked {date}. ": "Libros que faltan, según Wikidata, consultado el {date}. ",
  "Added “{title}” as Pending.": "Añadido “{title}” como Pendiente.",
  "{status} · next": "{status} · siguiente",
  "Not in your library": "No está en tu biblioteca",
  "Not yet yours · next ": "Aún no es tuyo · siguiente ",
  "Not yet yours ": "Aún no es tuyo ",
  "Add": "Añadir",
  "Add {title} as pending": "Añadir {title} como pendiente",
  "{title} (not yet yours)": "{title} (aún no es tuyo)",
  "{read} of {total} read": "{read} de {total} leídos",
  "{count} · Next: {next}": "{count} · Siguiente: {next}",

  // Challenges
  "Challenges": "Retos",
  "Personal goals to read further.": "Metas personales para leer más allá.",
  "A book by every Nobel laureate in Literature": "Un libro de cada Premio Nobel de Literatura",
  "Read at least one book by each winner. Each one you read sticks its cover in the album.": "Lee al menos un libro de cada ganador. Cada uno que leas pega su portada en el álbum.",
  "Getting the list of laureates…": "Obteniendo la lista de premiados…",
  "Couldn't get the list of laureates: {error}": "No se pudo obtener la lista de premiados: {error}",
  "Try again": "Reintentar",
  "of {total} laureates read": "de {total} premiados leídos",
  "{done} of {total} laureates read": "{done} de {total} premiados leídos",
  "Show": "Mostrar",
  "Missing": "Por leer",
  "Already read": "Leídos",
  "None read yet. The first one is waiting.": "Aún no has leído ninguno. El primero te espera.",
  "All read. Congratulations!": "Todos leídos. ¡Enhorabuena!",
  "List from the Nobel Prize, checked {date}. ": "Lista de la Fundación Nobel, consultada el {date}. ",
  "{year}, {name}: read “{title}”": "{year}, {name}: leído “{title}”",
  "{year}, {name}: “{title}”, {status}": "{year}, {name}: “{title}”, {status}",
  "{year}, {name}: not read yet": "{year}, {name}: aún sin leer",

  // Dashboard
  "Any year": "Cualquier año",
  "All statuses": "Todos los estados",
  "All types": "Todos los tipos",
  "All genres": "Todos los géneros",
  "All countries": "Todos los países",
  "Books": "Libros",
  "Time to read a book": "Días por libro",
  "Average length": "Longitud media",
  "Average rating": "Valoración media",
  "Nobel authors": "Autores Nobel",
  "No charts to show.": "No hay gráficos que mostrar.",
  "Bars or map": "Barras o mapa",
  "Pile of books": "Pila de libros",
  "Bookshelf": "Estantería",
  "Timeline of dots": "Línea de tiempo con puntos",
  "Donut": "Donut",
  "Share bar": "Barra de reparto",
  "People who gave or recommended": "Personas que regalaron o recomendaron",
  "Daily reading tracker": "Registro diario de lectura",
  "Daily reading tracker, {year}": "Registro diario de lectura, {year}",
  "Compare two years": "Comparar dos años",
  "Compare two values": "Comparar dos valores",
  "Who gave or recommended books": "Quién me regaló o recomendó libros",
  "{a} vs {b}": "{a} frente a {b}",
  "vs": "frente a",
  "{metric} by {dimension}": "{metric} por {dimension}",
  "Show as chart": "Ver como gráfico",
  "Show as table": "Ver como tabla",
  "Edit {title}": "Editar {title}",
  "Move {title} earlier": "Mover {title} antes",
  "Move {title} later": "Mover {title} después",
  "Remove {title}": "Quitar {title}",
  "Each measure has its own scale, so compare the two bars within a row.": "Cada medida tiene su propia escala, así que compara las dos barras de cada fila.",
  "Top {n} of {total}. The table shows all.": "Los {n} primeros de {total}. La tabla los muestra todos.",
  "1 book isn't shown because of missing data.": "1 libro no se muestra porque le faltan datos.",
  "{n} books aren't shown because of missing data.": "{n} libros no se muestran porque les faltan datos.",
  "Chart": "Gráfico",
  "Measure": "Medida",
  "Group by": "Agrupar por",
  "First year": "Primer año",
  "Second year": "Segundo año",
  "First": "Primero",
  "Second": "Segundo",
  "That breakdown needs at least two values with books before they can be compared.": "Esa agrupación necesita al menos dos valores con libros para poder compararlos.",
  "No data for this selection.": "No hay datos para esta selección.",
  "Loading the map…": "Cargando el mapa…",
  "The map couldn't load. The Table button shows the values.": "El mapa no pudo cargarse. El botón Tabla muestra los valores.",
  "Remove this chart?": "¿Quitar este gráfico?",
  "“{title}” will be taken off the dashboard. Your books aren't affected, and you can add it again with Add chart.": "“{title}” se quitará del panel. Tus libros no se ven afectados y puedes volver a añadirlo con Añadir gráfico.",
  "Remove chart": "Quitar gráfico",
  "No data": "Sin datos",
  "{share} of the total": "{share} del total",
  "Under 1%": "Menos del 1 %",
  "Column chart. Use the Table button for the values.": "Gráfico de columnas. Usa el botón Tabla para ver los valores.",
  "Zoom out": "Alejar",
  "Zoom in": "Acercar",
  "Reset": "Restablecer",
  "Show the whole world": "Ver el mundo entero",
  "Zoom": "Zoom",
  "Show by": "Ver por",
  "Continent": "Continente",
  "World map of {title}. Use the Table button for the values.": "Mapa del mundo de {title}. Usa el botón Tabla para ver los valores.",
  "Not on the map: {list}.": "No están en el mapa: {list}.",
  "Book": "Libro",
  "Days": "Días",
  "Still reading": "Leyéndolo aún",
  "% of total": "% del total",
  "Titles": "Títulos",
  "book": "libro",
  "books": "libros",
  "time": "vez",
  "times": "veces",
  "page": "página",
  "pages": "páginas",
  "reading": "lectura",
  "readings": "lecturas",
  "Format not set": "Formato sin indicar",
  "Each book is a slab in its group's pile. Use the Table button for the numbers.": "Cada libro es un bloque en la pila de su grupo. Usa el botón Tabla para ver los números.",
  "Each book is a spine on its group's shelf. Use the Table button for the numbers.": "Cada libro es un lomo en la estantería de su grupo. Usa el botón Tabla para ver los números.",
  "Each dot is a book, piled on its publication year. Use the Table button for the numbers.": "Cada punto es un libro, apilado en su año de publicación. Usa el botón Tabla para ver los números.",
  "Donut chart. The list beside it has the values.": "Gráfico de donut. La lista de al lado tiene los valores.",
  "of your {unit} are {value}": "de tus {unit} son en {value}",
  "Nobody yet. Fill in “Who or where it came from” on a book.": "Nadie todavía. Rellena “Quién o de dónde vino” en un libro.",
  "Person": "Persona",
  "Gifts": "Regalos",
  "Recommendations": "Recomendaciones",
  "1 gift": "1 regalo",
  "{n} gifts": "{n} regalos",
  "1 recommendation": "1 recomendación",
  "{n} recommendations": "{n} recomendaciones",
  "Not rated": "Sin valorar",
  "J F M A M J J A S O N D": "E F M A M J J A S O N D",
  "day with a book open in {year}": "día con un libro abierto en {year}",
  "days with a book open in {year}": "días con un libro abierto en {year}",
  "Daily reading tracker for {year}. Use the Table button for the dates.": "Registro diario de lectura de {year}. Usa el botón Tabla para ver las fechas.",
  "Choose a year in “Finished in” above to see its daily tracker.": "Elige un año en “Terminado en”, arriba, para ver su registro diario.",
  "Paler squares are books you're still reading.": "Las casillas más claras son libros que aún estás leyendo.",
  "Dashed outlines are books you're still reading.": "Los bordes discontinuos son libros que aún estás leyendo.",
  "1 reading finished this year has no start date, so it isn't drawn.": "1 lectura terminada este año no tiene fecha de inicio, así que no se dibuja.",
  "{n} readings finished this year have no start date, so they aren't drawn.": "{n} lecturas terminadas este año no tienen fecha de inicio, así que no se dibujan.",
  "No readings with a start date in {year}.": "No hay lecturas con fecha de inicio en {year}.",
  "Since {date}, still reading": "Desde el {date}, aún leyéndolo",
  "Each square is a book, in the column of its publication decade. Use the Table button for the numbers.": "Cada cuadrado es un libro, en la columna de su década de publicación. Usa el botón Tabla para ver los números.",
  "Each square is a year, darker with more books. Use the Table button for the numbers.": "Cada cuadrado es un año, más oscuro cuantos más libros. Usa el botón Tabla para ver los números.",
  "Books a year": "Libros por año",
  "{n} without data": "{n} sin datos",
  "1 book": "1 libro",
  "{n} books": "{n} libros",
};

// Stored values shown to the reader: statuses, genres, languages, labels from the server.
const ES_VALUES = {
  "pending": "Pendiente", "reading": "Leyendo", "read": "Leído", "abandoned": "Abandonado",
  "Pending": "Pendiente", "Reading": "Leyendo", "Read": "Leído", "Abandoned": "Abandonado",
  "Fiction": "Ficción", "Non-fiction": "No ficción",
  // The user's own names for these genres.
  "Heritage": "Costumbrismo", "Mystery": "Intriga", "Scientific dissemination": "Divulgación",
  "History": "Historia", "Tale": "Cuentos",
  "Drama": "Drama", "Science fiction": "Ciencia ficción", "Contemporary": "Contemporánea",
  "Dystopia/Utopia": "Distopía/Utopía", "Fantasy": "Fantasía", "Existential": "Existencial",
  "Adventure": "Aventura", "Humor": "Humor", "Crime": "Novela negra",
  "Philosophy": "Filosofía", "Psychology": "Psicología", "Science": "Ciencia", "Anthropology": "Antropología",
  "Spanish": "Español", "Portuguese": "Portugués", "English": "Inglés",
  "Paper": "Papel", "Ebook": "Ebook", "Audiobook": "Audiolibro",
  "gift": "Regalo", "recommendation": "Recomendación", "none": "Ninguno",
  "Gift": "Regalo", "Recommendation": "Recomendación", "None": "Ninguno",
  // Breakdowns and measures.
  "Fiction or non-fiction": "Ficción o no ficción", "Genre": "Género", "Language": "Idioma", "Author": "Autor",
  "Saga": "Saga", "Author's country": "País del autor", "Author's continent": "Continente del autor",
  "Status": "Estado", "Gift or recommendation": "Regalo o recomendación", "Who or where it came from": "Quién o de dónde vino",
  "Place read": "Lugar de lectura", "Format": "Formato", "Publication year": "Año de publicación",
  "Publication decade": "Década de publicación", "Month finished": "Mes terminado", "Month of the year": "Mes del año",
  "Year finished": "Año terminado", "Book length": "Longitud del libro", "Rating": "Valoración",
  "Books": "Libros", "Readings": "Lecturas", "Pages": "Páginas", "Average length": "Longitud media",
  "Average rating": "Valoración media",
  // Continents.
  "Africa": "África", "Asia": "Asia", "Europe": "Europa", "North America": "América del Norte",
  "South America": "América del Sur", "Oceania": "Oceanía", "Antarctica": "Antártida",
};

const MONTH_ABBREVIATIONS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
const ES_MONTHS = "ene feb mar abr may jun jul ago sep oct nov dic".split(" ");

function fill(text, vars) {
  return vars ? text.replace(/\{(\w+)\}/g, (match, name) => (name in vars ? String(vars[name]) : match)) : text;
}

function t(text, vars) {
  return fill(LANG === "es" && ES[text] !== undefined ? ES[text] : text, vars);
}

// Labels made on the server follow a few patterns, like "Jan 2026" or "1990s".
function tv(value) {
  if (value === null || value === undefined) return value;
  const text = String(value);
  if (LANG !== "es") return text;
  if (ES_VALUES[text] !== undefined) return ES_VALUES[text];
  let match = text.match(/^([A-Z][a-z]{2})( \d{4})?$/);
  if (match && MONTH_ABBREVIATIONS.includes(match[1])) return ES_MONTHS[MONTH_ABBREVIATIONS.indexOf(match[1])] + (match[2] || "");
  match = text.match(/^(\d{3,4})s$/);
  if (match) return `Años ${match[1]}`;
  match = text.match(/^Under (\d+) pages$/);
  if (match) return `Menos de ${match[1]} páginas`;
  match = text.match(/^(\d+)–(\d+) pages$/);
  if (match) return `${match[1]}–${match[2]} páginas`;
  match = text.match(/^(\d+)\+ pages$/);
  if (match) return `${match[1]} páginas o más`;
  return text;
}

// The page's own text, written in English in index.html. Text and the
// attributes people read are swapped once, when the page loads.
function translatePage(root = document.body) {
  if (LANG === "en") return;
  const swap = (text) => {
    const trimmed = text.replace(/\s+/g, " ").trim();
    if (!trimmed) return text;
    const done = ES[trimmed] !== undefined ? ES[trimmed] : ES_VALUES[trimmed];
    return done === undefined ? text : text.replace(text.trim(), done);
  };
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: (node) => (node.parentElement.closest("script, style, .only-en, .only-es") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT),
  });
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  nodes.forEach((node) => { node.textContent = swap(node.textContent); });
  root.querySelectorAll("[placeholder], [aria-label], [data-tip], optgroup[label]").forEach((element) => {
    for (const name of ["placeholder", "aria-label", "data-tip", "label"]) {
      if (element.hasAttribute(name)) element.setAttribute(name, swap(element.getAttribute(name)));
    }
  });
}
