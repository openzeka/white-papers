# Updates to a published page — a white paper or an explorer:
# _data/updates/<page_id>.yml.
#
# A page that grows after publication records each update once, for every
# language, in that file. Three types, all additions a reader who already
# knows the page should hear about:
#
#   section       a new section
#   measurements  new measured data, in a new or an existing section
#   method        a change in how results are measured, calculated or shown
#                 (an explorer's mechanism, a paper's estimator)
#
# Fixes are not updates: a corrected translation, a retitle, wording polish
# are never recorded (Emre, 8 December 2026: they are not to be published).
#
# This plugin turns the file into:
#
#   page.oz_updates   for _includes/updates.html, the panel near the top of the
#                     page (published / last updated, current status, every
#                     update with links to its sections);
#   section marks     a short "Added 20 December 2026" line under every heading
#                     an update names, linking back to its entry in the panel,
#                     written into the rendered page — the Markdown carries only
#                     explicit heading ids ({#thor}), the same in every language;
#   site.data["oz_updates"]
#                     every update of every page, for the changelog
#                     (_plugins/changelog.rb lists them as type "update").
#
# The home-page cards (_includes/paper-grid.html) read the data files directly
# for their "Updated …" line.
#
# The build fails on anything that would show a broken update: an unknown
# type, missing text for the language being built, dates out of order or
# before publication, a section id the page does not have, or a page with
# updates but no {% include updates.html %}. _tools/check_updates.py checks the
# same before a build.
#
# Runs once per language (polyglot builds each language as its own pass), at
# :pre_render, before _plugins/changelog.rb reads site.data["oz_updates"] —
# Jekyll runs hooks of equal priority in load order, and this file is given
# :high priority to make that explicit.

module OzUpdates
  TYPES = %w[section measurements method].freeze
  MARKER = "data-oz-updates"

  def self.date(v, where)
    v.respond_to?(:to_date) && !v.is_a?(String) ? v.to_date : Date.parse(v.to_s)
  rescue ArgumentError
    raise "#{where}: date #{v.inspect} is not YYYY-MM-DD"
  end

  def self.fmt(d, months)
    "#{d.day} #{months[d.month - 1]} #{d.year}"
  end

  # page.oz_updates for one page.
  def self.build(page, data, lang)
    id = page.data["page_id"]
    where = "_data/updates/#{id}.yml"
    raise "#{where}: needs an `updates:` list" unless data.is_a?(Hash) && data["updates"].is_a?(Array) && !data["updates"].empty?
    published = page.data["date"] && date(page.data["date"], "#{page.path}: front matter")
    seen = Hash.new(0)
    prev = nil
    entries = data["updates"].each_with_index.map do |e, i|
      w = "#{where} update #{i + 1}"
      raise "#{w}: type must be one of #{TYPES.join(', ')}" unless TYPES.include?(e["type"])
      d = date(e["date"], w)
      raise "#{w}: #{d} is newer than the update above it — keep newest first" if prev && d > prev
      raise "#{w}: #{d} is before the page's publication date #{published}" if published && d < published
      prev = d
      text = (e["text"] || {})[lang].to_s.strip
      raise "#{w}: no #{lang} text" if text.empty?
      key = d.strftime("%Y-%m-%d")
      seen[key] += 1
      { "date" => d.to_time, "type" => e["type"], "text" => text,
        "sections" => Array(e["sections"]).map(&:to_s),
        "anchor" => "update-#{key}#{seen[key] > 1 ? "-#{seen[key]}" : ''}" }
    end
    status = data["status"] && data["status"][lang].to_s.strip
    raise "#{where}: status has no #{lang} text" if data["status"] && status.empty?
    { "published" => published&.to_time, "updated" => entries.first["date"],
      "status" => status, "entries" => entries }
  end

  # Writes a mark under every heading an update names, and the heading's text
  # into the panel's section links. Raises on an id the page does not have.
  def self.mark(page, strings, months)
    html = page.output
    u = page.data["oz_updates"]
    raise "#{page.path}: has updates (_data/updates/#{page.data['page_id']}.yml) but no {% include updates.html %}" unless html.include?(MARKER)
    by_section = Hash.new { |h, k| h[k] = [] }
    u["entries"].each { |e| e["sections"].each { |s| by_section[s] << e } }
    by_section.each do |sid, list|
      re = /<h([2-6])\b[^>]*\sid="#{Regexp.escape(sid)}"[^>]*>(.*?)<\/h\1>/m
      m = html.match(re) or raise "#{page.path}: _data/updates/#{page.data['page_id']}.yml names section ##{sid}, but no heading on the page has that id — give the heading {##{sid}} in every language (the id must start with a letter)"
      title = m[2].gsub(/<a\b[^>]*class="anchor-heading"[^>]*>.*?<\/a>/m, "").gsub(/<[^>]+>/, "").strip
      links = list.map do |e|
        %(<a href="##{e['anchor']}">#{strings["mark_#{e['type']}"]} #{fmt(e['date'].to_date, months)}</a>)
      end
      mark = %(<p class="oz-upd-mark" data-type="#{list.first['type']}">#{links.join(' · ')}</p>)
      html = html.sub(re) { |h| h + mark }
      html = html.gsub(%(<a class="oz-upd-sec" href="##{sid}"></a>)) { %(<a class="oz-upd-sec" href="##{sid}">#{title}</a>) }
    end
    page.output = html
  end
end

Jekyll::Hooks.register :site, :pre_render, priority: :high do |site, payload|
  lang = site.active_lang || site.config["default_lang"]
  all = site.data["updates"] || {}
  list = []
  site.pages.each do |p|
    id = p.data["page_id"]
    next unless id && all.key?(id) && (p.data["lang"] || site.config["default_lang"]) == lang
    u = OzUpdates.build(p, all[id], lang)
    p.data["oz_updates"] = u
    # oz_category: _plugins/paper_categories.rb has moved papers under their category.
    kind = if p.data["oz_category"] || p.data["parent"] == "White Papers" then "paper"
           elsif p.data["permalink"].to_s.end_with?("-inference-benchmarks/") then "explorer"
           else raise "_data/updates/#{id}.yml: updates are for white papers and explorers only"
           end
    u["entries"].each do |e|
      list << e.merge("page_id" => id, "title" => p.data["title"], "permalink" => p.data["permalink"], "kind" => kind)
    end
  end
  site.data["oz_updates"] = list
  payload["site"]["data"]["oz_updates"] = list if payload["site"] && payload["site"]["data"]
end

Jekyll::Hooks.register :pages, :post_render do |page|
  next unless page.data["oz_updates"]
  site = page.site
  lang = site.active_lang || site.config["default_lang"]
  strings = site.data[lang]["strings"]
  OzUpdates.mark(page, strings["updates"], strings["months"])
end
