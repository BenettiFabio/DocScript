-- https://stackoverflow.com/questions/62831191/using-span-for-font-color-in-pandoc-markdown-for-both-html-and-pdf
-- https://bookdown.org/yihui/rmarkdown-cookbook/font-color.html
-- https://ulriklyngs.com/post/2019/02/20/how-to-use-pandoc-filters-for-advanced-customisation-of-your-r-markdown-documents/

function Span(el)
  local stylestr = el.attributes.style or ""
  -- span senza stile (es. ancora []{#id}): lascialo a pandoc, che crea \label{id}
  if stylestr == "" and not el.classes:includes("underline") then
    return nil
  end
  stylestr = stylestr:gsub("%s+", " ")  -- Normalizza spazi

  -- Estrazione proprietà CSS
  local fg_color = string.match(stylestr, "color:%s*([^;]+);")
  local bg_color = string.match(stylestr, "background%-color:%s*([^;]+);")
  local underline = string.match(stylestr, "text%-decoration:%s*underline") or el.classes:includes("underline")

  -- Mappa colori di sfondo → LaTeX custom colors
  local color_map = {
    yellow = "hlyellow",
    red = "hlred",
    green = "hlgreen",
    violet = "hlviolet",
    orange = "hlorange",
    skyblue = "hlskyblue"
  }

  if bg_color and color_map[bg_color] then
    bg_color = color_map[bg_color]
  end

  -- Generazione LaTeX
  if FORMAT:match('latex') then
    local inner = pandoc.utils.stringify(el.content)

    -- Applica colore del testo solo se non c'è l'evidenziatore
    if fg_color and not bg_color then
      inner = "\\textcolor{" .. fg_color .. "}{" .. inner .. "}"
    end

    -- Applica sfondo (evidenziazione)
    if bg_color then
      inner = "\\colorbox{" .. bg_color .. "}{" .. inner .. "}"
    end

    -- Applica sottolineatura
    if underline then
      inner = "\\underline{" .. inner .. "}"
    end

    -- mantieni l'eventuale ancora dello span
    if el.identifier and el.identifier ~= "" then
      inner = "\\phantomsection\\label{" .. el.identifier .. "}" .. inner
    end
    return pandoc.RawInline("latex", inner)
  else
    -- In altri formati (HTML, ecc.) non alteriamo l'output
    return el
  end
end

function RawBlock(el)
  if el.format == "markdown" or el.format == "latex" then
    -- Sostituzione dei caratteri box-drawing con ASCII
    local replacements = {
      ["├"] = "|",
      ["└"] = "`",
      ["─"] = "-",
      ["│"] = "|",
      ["┌"] = "+",
      ["┐"] = "+",
      ["┬"] = "+",
      ["┴"] = "+",
      ["┼"] = "+",
      ["╰"] = "`",
      ["╭"] = "+",
    }

    local text = el.text
    for k, v in pairs(replacements) do
      text = text:gsub(k, v)
    end
    return pandoc.RawBlock(el.format, text)
  end
end

function CodeBlock(el)
  -- Stessa cosa per blocchi di codice veri e propri
  local replacements = {
    ["├"] = "|",
    ["└"] = "`",
    ["─"] = "-",
    ["│"] = "|",
    ["┌"] = "+",
    ["┐"] = "+",
    ["┬"] = "+",
    ["┴"] = "+",
    ["┼"] = "+",
    ["╰"] = "`",
    ["╭"] = "+",
  }

  local text = el.text
  for k, v in pairs(replacements) do
    text = text:gsub(k, v)
  end
  return pandoc.CodeBlock(text, el.attr)
end

-- per convertire i blocchi delle immagini con dimensione
-- function Image(img)
--   local width = img.attributes["width"] or "\\linewidth"
--   local path = img.src
--   local latex = string.format("\\includegraphics[width=%s]{%s}", width, path)

--   -- Restituisce sempre RawInline
--   return pandoc.RawInline("latex", latex)
-- end

function Image(img)
  if not FORMAT:match("^latex") then
    return img  -- lascia l'immagine intatta per epub/html
  end

  local raw_width = img.attributes["width"]
  local width

  if raw_width then
    -- Se è una percentuale (es. 50%), converti in frazione di \linewidth
    local percent = raw_width:match("^(%d+)%%$")
    if percent then
      local fraction = tonumber(percent) / 100
      width = string.format("%.3f\\linewidth", fraction)
    else
      -- Usa il valore così com'è (es. "5cm" o "\\linewidth")
      width = raw_width
    end
  else
    width = "\\linewidth"
  end

  local path = img.src
  local latex = string.format("\\includegraphics[width=%s]{%s}", width, path)

  return pandoc.RawInline("latex", latex)
end

-- Funzione per gestire i div
function Div(el)
  if el.attributes.style == "text-align:center;" then
    if FORMAT:match("^latex") then
      -- Blocchi centrati
      table.insert(el.content, 1, pandoc.RawBlock('latex', '\\begin{center}'))
      table.insert(el.content, pandoc.RawBlock('latex', '\\end{center}'))
      return el.content
    else
      -- Se non Latex (quindi epub) lascia il div cosí com'é
      return el
    end

  elseif el.attributes.style == "page-break-after: always;" then
    -- Interruzione di pagina
    if FORMAT:match("^latex") then
      return pandoc.RawBlock('latex', '\\newpage')
    else
      -- se epub puó rimanere cosí com'é 
      return el
    end

  else
    -- Altri div rimangono invariati
    return el
  end
end

-- include-pdf 
function Para(el)
  -- Se il paragrafo contiene esattamente un Link
  if #el.content == 1 and el.content[1].t == "Link" then
    local link = el.content[1]
    local target = link.target
    if target:match("%.pdf$") then
      if FORMAT == "latex" then
        return pandoc.RawBlock("latex", "\\includepdf[pages=-]{" .. target .. "}")
      else
        return el  -- normale link per HTML/preview
      end
    end
  end
end

-- Gestione della larghezza delle Tabelle
--
-- Algoritmo "auto layout" (come i browser):
--   * per ogni colonna si misura il minimo (parola più lunga) e il naturale
--     (riga più lunga senza andare a capo), in caratteri;
--   * le celle unite (col_span > 1) distribuiscono il loro fabbisogno sulle
--     colonne che coprono;
--   * se la tabella ci sta, ogni colonna prende la sua larghezza naturale
--     (tabella compatta, non a tutta pagina);
--   * altrimenti ogni colonna riceve il suo minimo e lo spazio rimasto va alle
--     colonne in proporzione al testo che devono ancora contenere: una colonna
--     con una o due parole resta stretta, la descrizione lunga prende il resto.
-- Gli identificatori lunghi con '_' (ICC_SET_USER_ENABLED) possono andare a
-- capo dopo '_' invece di sbordare nella colonna accanto.

local LINE_CHARS = 92   -- caratteri (10pt) che stanno in \linewidth
local CELL_PAD = 1.5    -- margine di sicurezza per colonna, in caratteri
local BOLD = 1.15       -- il grassetto è più largo
local SEP_CHARS = 2     -- spazio fra colonne (2*\tabcolsep) in caratteri
local LONG_CELL = 30     -- una cella con una riga più lunga rende la tabella "di testo" (tutta larghezza)
local DESC_LABEL = 0.17   -- larghezza colonna etichetta delle tabelle "Description:"
local US_WORD = 18      -- oltre questa lunghezza una parola con '_' può spezzarsi

-- '<br>' nelle celle delle pipe table -> a capo vero
function RawInline(el)
  if el.format == "html" and el.text:match("^<[bB][rR]%s*/?>$") then
    return pandoc.LineBreak()
  end
end

local function ulen(s)
  return utf8.len(s) or #s
end

-- larghezza stimata in caratteri "medi": maiuscole e '_' sono più larghe
local function twidth(s)
  local _, up = s:gsub("[A-Z_]", "")
  return ulen(s) + 0.35 * up
end

-- misura una cella: lunghezza della riga più lunga e della parola più lunga
local function measureCell(blocks)
  local maxLine, maxWord, line, word = 0, 0, 0, 0
  local scale = 1

  local function endWord()
    if word > maxWord then maxWord = word end
    word = 0
  end
  local function endLine()
    endWord()
    if line > maxLine then maxLine = line end
    line = 0
  end
  local function addWord(len, eff)
    word = word + (eff or len) * scale
    line = line + len * scale
  end

  local inlines, blocksF
  function inlines(list)
    for _, il in ipairs(list) do
      local t = il.t
      if t == "Str" then
        local len = twidth(il.text)
        local eff = len
        if il.text:find("_") and ulen(il.text) > US_WORD then
          local seg = 0
          for p in il.text:gmatch("[^_]+") do seg = math.max(seg, twidth(p) + 1) end
          eff = math.max(seg, US_WORD)
        end
        addWord(len, eff)
      elseif t == "Space" or t == "SoftBreak" then
        endWord(); line = line + 1
      elseif t == "LineBreak" then
        endLine()
      elseif t == "Code" then
        addWord(twidth(il.text))
      elseif t == "Math" then
        local s = il.text:gsub("\\math%a+", ""):gsub("\\%a+", "x"):gsub("[{}%s]", "")
        if il.mathtype == "DisplayMath" then
          -- formula centrata su una riga sua: la colonna diventa "di testo"
          -- (larga), così la centratura si vede
          endLine()
          word = math.ceil(ulen(s) * 0.8)
          line = math.max(word, LONG_CELL + 1)
          endLine()
        else
          addWord(math.ceil(ulen(s) * 0.8))
        end
      elseif t == "RawInline" then
        if il.format == "latex" then
          local s = il.text:gsub("\\%a+", ""):gsub("[{}]", "")
          for w in s:gmatch("%S+") do addWord(ulen(w)); endWord(); line = line + 1 end
        end
      elseif t == "Strong" then
        local old = scale; scale = BOLD; inlines(il.content); scale = old
      elseif il.content then
        inlines(il.content)
      end
    end
  end
  function blocksF(list)
    for _, b in ipairs(list) do
      if b.t == "Plain" or b.t == "Para" then
        inlines(b.content); endLine()
      elseif b.t == "CodeBlock" then
        for l in (b.text .. "\n"):gmatch("([^\n]*)\n") do
          line = ulen(l); word = line; endLine()
        end
      elseif b.t == "BulletList" or b.t == "OrderedList" then
        for _, item in ipairs(b.content) do line = 2; blocksF(item) end
      elseif b.t == "LineBlock" then
        for _, l in ipairs(b.content) do inlines(l); endLine() end
      elseif b.content and type(b.content) == "table" then
        blocksF(b.content)
      end
    end
  end

  blocksF(blocks)
  endLine()
  return maxLine, maxWord
end

-- inserisce un punto di a capo dopo ogni '_' (solo LaTeX)
local function breakableUnderscores(el)
  return pandoc.walk_block(el, {
    Str = function(s)
      if not s.text:find("_") or ulen(s.text) <= US_WORD then return nil end
      local out = pandoc.List()
      local parts = {}
      for p in (s.text .. "_"):gmatch("([^_]*)_") do table.insert(parts, p) end
      for i, p in ipairs(parts) do
        if p ~= "" then out:insert(pandoc.Str(p)) end
        if i < #parts then out:insert(pandoc.RawInline("latex", "\\_\\allowbreak{}")) end
      end
      return out
    end
  })
end

function Table(el)
  local n = #el.colspecs
  if n == 0 then return el end

  local minC, maxC, spanned = {}, {}, {}
  for i = 1, n do minC[i] = 1; maxC[i] = 1 end

  -- scorre le righe tenendo conto delle celle unite (row_span / col_span)
  local function scan(rows, occupied, base)
    for r, row in ipairs(rows) do
      local c = 1
      for _, cell in ipairs(row.cells) do
        while occupied[(base + r) .. ":" .. c] do c = c + 1 end
        local rs, cs = cell.row_span or 1, cell.col_span or 1
        for a = 0, rs - 1 do
          for b = 0, cs - 1 do occupied[(base + r + a) .. ":" .. (c + b)] = true end
        end
        if c <= n then
          local ml, mw = measureCell(cell.contents)
          if cs == 1 then
            minC[c] = math.max(minC[c], mw)
            maxC[c] = math.max(maxC[c], ml)
          else
            table.insert(spanned, { c = c, cs = math.min(cs, n - c + 1), ml = ml, mw = mw })
          end
        end
        c = c + cs
      end
    end
    return base + #rows
  end

  local occupied, base = {}, 0
  if el.head and el.head.rows then base = scan(el.head.rows, occupied, base) end
  for _, tb in ipairs(el.bodies) do
    base = scan(tb.head, occupied, base)
    base = scan(tb.body, occupied, base)
  end
  if el.foot and el.foot.rows then scan(el.foot.rows, occupied, base) end

  -- le celle unite chiedono spazio alle colonne che coprono
  for _, s in ipairs(spanned) do
    local sepIn = SEP_CHARS * (s.cs - 1)
    local sumMin, sumMax = 0, 0
    for k = s.c, s.c + s.cs - 1 do sumMin = sumMin + minC[k]; sumMax = sumMax + maxC[k] end
    if s.mw > sumMin + sepIn then
      local add = (s.mw - sumMin - sepIn) / s.cs
      for k = s.c, s.c + s.cs - 1 do minC[k] = minC[k] + add end
    end
    if s.ml > sumMax + sepIn then
      local add = (s.ml - sumMax - sepIn) / s.cs
      for k = s.c, s.c + s.cs - 1 do maxC[k] = maxC[k] + add end
    end
  end

  local avail = LINE_CHARS - SEP_CHARS * n
  local sumMin, sumMax = 0, 0
  for i = 1, n do
    minC[i] = minC[i] + CELL_PAD; maxC[i] = maxC[i] + CELL_PAD
    if maxC[i] < minC[i] then maxC[i] = minC[i] end
    sumMin = sumMin + minC[i]; sumMax = sumMax + maxC[i]
  end

  local w = {}
  -- tabella "di testo" (almeno una cella con una riga lunga): a tutta larghezza,
  -- come le descrizioni; le tabelle con solo celle brevi (pacchetti comando,
  -- bit) restano compatte per leggerle a colpo d'occhio
  local textual = false
  for i = 1, n do
    if maxC[i] - CELL_PAD > LONG_CELL then textual = true end
  end
  -- tabelle pacchetto (intestazione Field | Value | Byte): sempre compatte
  local hr = el.head and el.head.rows and el.head.rows[1]
  if hr and #hr.cells >= 1 and pandoc.utils.stringify(hr.cells[1].contents) == "Field" then
    textual = false
  end

  if sumMax <= avail and textual then
    -- lo spazio in più va solo alle colonne di testo lungo
    local extra, sumLong = avail - sumMax, 0
    for i = 1, n do
      if maxC[i] - CELL_PAD > LONG_CELL then sumLong = sumLong + maxC[i] end
    end
    for i = 1, n do
      w[i] = maxC[i]
      if maxC[i] - CELL_PAD > LONG_CELL then w[i] = w[i] + extra * maxC[i] / sumLong end
    end
  elseif sumMax <= avail then
    for i = 1, n do w[i] = maxC[i] end
  elseif sumMin >= avail then
    for i = 1, n do w[i] = minC[i] * avail / sumMin end
  else
    local rest, slack = avail - sumMin, sumMax - sumMin
    for i = 1, n do w[i] = minC[i] + rest * (maxC[i] - minC[i]) / slack end
  end

  for i = 1, n do
    el.colspecs[i] = { el.colspecs[i][1], w[i] / avail }
  end

  -- Description dei comandi: stessa colonna etichetta in tutto il documento
  if n == 2 and el.bodies[1] and el.bodies[1].body[1] then
    local first = pandoc.utils.stringify(el.bodies[1].body[1].cells[1].contents)
    if first == "Description:" then
      el.colspecs[1] = { el.colspecs[1][1], DESC_LABEL }
      el.colspecs[2] = { el.colspecs[2][1], 1 - DESC_LABEL }
    end
  end

  if FORMAT:match("latex") then
    el = breakableUnderscores(el)
    -- $$..$$ nelle celle: pandoc le scrive inline (\(..\)) nelle celle
    -- semplici; le rendiamo una riga a sé, centrata, come i blocchi $$
    el = el:walk({
      -- ancora vuota []{#id}: a inizio cella \phantomsection crea una riga in
      -- più (il testo finisce sotto le altre colonne); \leavevmode lo evita
      Span = function(s)
        if s.identifier ~= "" and #s.content == 0 then
          return pandoc.RawInline("latex",
            "\\leavevmode\\phantomsection\\label{" .. s.identifier .. "}")
        end
      end,
      Math = function(m)
        if m.mathtype == "DisplayMath" then
          return pandoc.RawInline("latex",
            "\\par{\\centering\\vspace{2pt}$\\displaystyle " .. m.text .. "$\\par}")
        end
      end
    })
  end
  return el
end

-- Mappa emoji shortcode in formato github --> comando LaTeX Typicons
local emoji_map = {
  warning = "\\tiWarningOutline",
  -- aggiungi qui altre mappature se ti servono
  -- esempio:
  -- info    = "\\tiInfoOutline",
  -- error   = "\\tiErrorOutline",
  information_source = "\\tiInfoLargeOutline",
  white_check_mark = "\\tiInputChecked",
  bookmark = "\\tiBookmark",
  no_entry_sign = "\\tiCancel",
  x = "\\tiDelete",
  computer = "\\tiDeviceDesktop",
  heavy_minus_sign = "\\tiMinusOutline",
  wrench = "\\tiSpanner",
  bulb = "\\tiLightbulb",
  key = "\\tiKeyOutline",
  star = "\\tiStar",
  -- ... 
}

-- Funzione di utilità: verifica se il blocco è un RawInline LaTeX
local function is_latex_raw(inline)
  return inline.t == "RawInline" and inline.format == "latex"
end

-- Converte un testo del tipo ":warning:" in un Inline Raw LaTeX
local function emoji_to_latex(shortcode)
  local cmd = emoji_map[shortcode]
  if not cmd then return nil end
  -- Aggiunge uno spazio alla fine del comando LaTeX
  local cmd_with_space = cmd .. "\\ "
  -- Ritorna un RawInline LaTeX contenente il comando (con spazio LaTeX)
  return pandoc.RawInline("latex", cmd_with_space)
end

-- --------------------------------------------------------------------
-- 1. Trasforma le emoji presenti nei paragrafi (e in altri blocchi
--    di tipo Inlines) quando il target è LaTeX.
-- --------------------------------------------------------------------
-- 3️  Funzione principale: opera su ogni Inline di tipo Str
function Inline(el)
  -- Operiamo solo se il formato di destinazione è LaTeX
  if not FORMAT:match("^latex") then return nil end

  if el.t ~= "Str" then return nil end   -- gestiamo solo stringhe

  -- Pattern che accetta lettere, cifre e underscore:
  --   :nome:          → %w+
  --   :nome_con_ _:   → %w[_%w]*
  local pattern = ":(%w[_%w]*)%:"

  local new_inlines = {}
  local start = 1

  while true do
    local s, e, name = el.text:find(pattern, start)
    if not s then
      -- Nessun altro match: aggiungi il resto della stringa
      table.insert(new_inlines,
        pandoc.Str(el.text:sub(start)))
      break
    end

    -- Parte precedente all'emoji (se presente)
    if s > start then
      table.insert(new_inlines,
        pandoc.Str(el.text:sub(start, s - 1)))
    end

    -- Conversione emoji → LaTeX (se conosciuta)
    local latex = emoji_to_latex(name)
    if latex then
      table.insert(new_inlines, latex)
    else
      -- Emoji sconosciuta: mantieni il testo originale
      table.insert(new_inlines,
        pandoc.Str(":" .. name .. ":"))
    end

    start = e + 1
  end

  -- Restituiamo una lista di inlines (o l’unico elemento)
  if #new_inlines > 1 then
    return pandoc.Inlines(new_inlines)
  else
    return new_inlines[1]
  end
end

-- --------------------------------------------------------------------
-- 2. (Facoltativo) Rimuove le emoji dai formati non‑LaTeX.
--    Se preferisci mantenere il testo “:warning:” anche in HTML, commenta
--    questa funzione.
-- --------------------------------------------------------------------
-- function Str(el)
--   if not FORMAT:match("^latex") then
--     -- Sostituisci gli shortcode con una stringa vuota oppure con
--     -- un fallback testuale a tua scelta.
--     -- local cleaned = el.text:gsub(":(%w+):", "")
--     -- pattern: tra i due due punti sono accettati solo caratteri alfanumerici e l’underscore (_).
--     local cleaned = el.text:gsub(":(%w[_%w]*)%:", "")
--     if cleaned ~= el.text then
--       return pandoc.Str(cleaned)
--     end
--   end
--   return nil
-- end