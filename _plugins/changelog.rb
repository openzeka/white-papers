# The changelog: _data/changelog.yml, resolved for the language being built into
# site.data["oz_changelog"] and read by _includes/changelog.html (the
# /changelog/ page and the home-page block).
#
# The entries are written by hand, plus one "update" entry per update of a
# white paper or an explorer, taken from _data/updates/ (resolved by
# _plugins/updates.rb into site.data["oz_updates"], which runs first) — an
# update is written once, in its page's file, never in changelog.yml.
# This turns each entry's reference into a link in the reader's language: page (a page_id) → that page's title and
# permalink, run → the LLM run's permanent page, vlm → the VLM run's page, cv →
# the CV result's page. An
# id that does not resolve fails the build, so no link can point nowhere.
#
# Runs at :site, :pre_render — after every generator, so the run pages
# (_plugins/benchmark-pages.rb) already carry oz_permalink — and once per
# language, because polyglot builds each language as its own pass.

module OzChangelog
  TYPES = %w[paper benchmarks vlm cv].freeze   # written in changelog.yml; "update" comes from _data/updates/
  # The reference each type needs.
  NEEDS = { "paper" => "page", "benchmarks" => "run", "vlm" => "vlm", "cv" => "cv" }.freeze

  def self.build(site)
    lang = site.active_lang || site.config["default_lang"]
    pages = {}
    site.pages.each do |p|
      id = p.data["page_id"]
      pages[id] = p if id && (p.data["lang"] || site.config["default_lang"]) == lang
    end
    llm = ((site.data["oz_llm"] || {})["benchmarks"] || []).to_h { |r| [r["id"], r] }
    cv = ((site.data["oz_cv"] || {})["oz_rows"] || []).to_h { |r| [r["id"], r] }
    vlm = ((site.data["oz_vlm"] || {})["benchmarks"] || []).to_h { |r| [r["id"], r] }

    seen = Hash.new(0)
    written = (site.data["changelog"] || []).each_with_index.map do |e, i|
      where = "_data/changelog.yml entry #{i + 1} (#{e['date']})"
      raise "#{where}: type must be one of #{TYPES.join(', ')}" unless TYPES.include?(e["type"])
      run = nil
      text = (e["text"] || {})[lang].to_s.strip
      raise "#{where}: no #{lang} text" if text.empty?
      link =
        if e["run"]
          r = llm[e["run"]] or raise "#{where}: run #{e['run'].inspect} is not in the LLM store (assets/data/llm-benchmarks/)"
          run = { "id" => r["id"], "model" => r["model"], "device" => r["device"], "variant" => "#{r['quantization']} #{r['engine']}" }
          { "title" => "#{r['model']} — #{r['device']}", "url" => r["oz_permalink"] }
        elsif e["vlm"]
          r = vlm[e["vlm"]] or raise "#{where}: VLM run #{e['vlm'].inspect} is not in the VLM store (assets/data/vlm-benchmarks/)"
          run = { "id" => r["id"], "model" => r["model"], "device" => r["device"], "variant" => "#{r['quantization']} #{r['engine']}" }
          { "title" => "#{r['model']} — #{r['device']}", "url" => r["oz_permalink"] }
        elsif e["cv"]
          r = cv[e["cv"]] or raise "#{where}: CV result #{e['cv'].inspect} is not in assets/data/cv-benchmarks/"
          run = { "id" => r["id"], "model" => r["model"], "device" => r["device"], "variant" => r["precision"].to_s }
          { "title" => "#{[r['model'], r['precision']].compact.join(' ')} — #{r['device']}", "url" => r["oz_permalink"] }
        elsif e["page"]
          p = pages[e["page"]] or raise "#{where}: page_id #{e['page'].inspect} has no #{lang} page"
          { "title" => p.data["title"], "url" => p.data["permalink"] }
        end
      raise "#{where}: a #{e['type']} entry needs #{NEEDS[e['type']]}" if link.nil?
      date = Date.parse(e["date"].to_s)
      key = "#{date.strftime('%Y-%m-%d')}-#{e['type']}"
      seen[key] += 1
      { "date" => date.to_time, "type" => e["type"], "text" => text, "link" => link, "run" => run,
        "anchor" => "c-#{key}#{seen[key] > 1 ? "-#{seen[key]}" : ''}" }
    end
    # Updates link to their first section, or to their entry in the page's
    # panel when they name none. Kind (paper / explorer) picks the tag's label.
    updates = (site.data["oz_updates"] || []).map do |u|
      key = "#{u['date'].strftime('%Y-%m-%d')}-update"
      seen[key] += 1
      { "date" => u["date"], "type" => "update", "kind" => u["kind"], "text" => u["text"],
        "link" => { "title" => u["title"], "url" => "#{u['permalink']}##{u['sections'].first || u['anchor']}" },
        "anchor" => "c-#{key}#{seen[key] > 1 ? "-#{seen[key]}" : ''}" }
    end
    # Newest first; on the same day, changelog.yml's own order, then updates.
    (written + updates).each_with_index.sort_by { |e, i| [-e["date"].to_date.jd, i] }.map(&:first)
  end
end

# The home page's "What's new" (_includes/whats-new.html), from the resolved
# changelog: a lead item with more papers and updates under it ("Also new"),
# and a feed of benchmark groups beside it.
#
# Runs added on the same day, of the same kind, on the same device become one
# group ("Qwen4-35B-A3B — RTX PRO 6000", three variants each linking to its own
# run page; the title opens the explorer at the first, or a lone run's own
# page), so one busy day cannot fill the feed. The changelog itself stays
# one entry per run.
#
# The lead is the newest white paper or update of the last LEAD_DAYS days —
# what the site most wants a returning reader to see — or, when there is none,
# the newest group. Up to MAX more papers and updates are sent for "Also new"
# and up to MAX groups for the feed; the include's script shows as many of
# each as make the two columns the same height.
module OzWhatsNew
  LEAD_DAYS = 45
  MAX = 8
  EXPLORER = { "benchmarks" => "/llm-inference-benchmarks/", "vlm" => "/vlm-inference-benchmarks/",
               "cv" => "/cv-inference-benchmarks/" }.freeze

  def self.groups(list)
    out = []
    list.each do |e|
      r = e["run"]
      g = out.last
      if r && g && g["run_group"] && g["type"] == e["type"] && g["date"] == e["date"] && g["device"] == r["device"]
        g["entries"] << e
      else
        out << { "type" => e["type"], "kind" => e["kind"], "date" => e["date"], "device" => r && r["device"],
                 "run_group" => !r.nil?, "entries" => [e] }
      end
    end
    out.each do |g|
      first = g["entries"].first
      g["count"] = g["entries"].size
      g["anchor"] = first["anchor"]
      if g["run_group"]
        models = g["entries"].map { |x| x["run"]["model"] }.uniq
        g["title"] = models.size == 1 ? "#{models.first} — #{g['device']}" : g["device"]
        g["url"] = g["count"] == 1 ? first["link"]["url"] : "#{EXPLORER[g['type']]}##{first['run']['id']}"
        # One model: the variants, each to its run page. Several: the models.
        g["parts"] =
          if models.size == 1
            g["entries"].map { |x| { "label" => x["run"]["variant"], "url" => x["link"]["url"] } }
          else
            models.map { |m| x = g["entries"].find { |y| y["run"]["model"] == m }; { "label" => m, "url" => x["link"]["url"] } }
          end
        g["more"] = [g["parts"].size - 4, 0].max
        g["parts"] = g["parts"].first(4)
      else
        g["title"] = first["link"]["title"]
        g["url"] = first["link"]["url"]
        g["text"] = first["text"]
      end
      g.delete("entries")
    end
    out
  end

  def self.build(site, list)
    lang = site.active_lang || site.config["default_lang"]
    now = site.time.to_date
    gs = groups(list)
    writing = lambda { |g| %w[paper update].include?(g["type"]) }
    lead = gs.find { |g| writing.(g) && g["date"].to_date >= now - LEAD_DAYS } || gs.first
    return { "lead" => nil, "feed" => [] } unless lead
    if lead["type"] == "paper"
      p = site.pages.find { |x| x.data["permalink"] == lead["url"] && (x.data["lang"] || site.config["default_lang"]) == lang }
      lead = lead.merge("card_tag" => p && p.data["card_tag"])
    end
    # Left column: papers and updates. Right column: benchmark groups.
    also = gs.select { |g| writing.(g) && g["anchor"] != lead["anchor"] }.first(MAX)
    feed = gs.reject { |g| writing.(g) || g["anchor"] == lead["anchor"] }.first(MAX)
    { "lead" => lead.merge("also" => also), "feed" => feed }
  end
end

Jekyll::Hooks.register :site, :pre_render do |site, payload|
  list = OzChangelog.build(site)
  site.data["oz_changelog"] = list
  payload["site"]["data"]["oz_changelog"] = list if payload["site"] && payload["site"]["data"]
  news = OzWhatsNew.build(site, list)
  site.data["oz_whatsnew"] = news
  payload["site"]["data"]["oz_whatsnew"] = news if payload["site"] && payload["site"]["data"]
end
