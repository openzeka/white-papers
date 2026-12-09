# White paper categories (_data/paper_categories.yml), applied at build time.
#
# For each language pass, every paper (parent: White Papers) gets
#   oz_category  the id of its category
#   oz_rank      its place in that category by publication date (`date`),
#                newest first (Emre, 8 Dec 2026)
# which the sidebar (_includes/components/nav.html, a site copy of the
# theme's) and the /papers/ tables (_includes/paper-catalog.html) read.
#
# A category is not a page and not a link (Emre, 8 Dec 2026): no page is
# generated, the papers keep `parent: White Papers` (so breadcrumbs, llms.txt
# and check_papers.py are unchanged), and `nav_order` still orders the README
# table. A paper in no category, in two, or a category naming a page that does
# not exist stops the build — check_papers.py says the same before a build.

require "time"

module OzPaperCategories
  PARENT = "White Papers".freeze

  def self.time(d)
    d.respond_to?(:to_time) ? d.to_time : Time.parse(d.to_s)
  end

  class Generator < Jekyll::Generator
    # Before visibility.rb (:low) and benchmark-pages.rb (:lowest).
    priority :high

    def generate(site)
      data = site.data["paper_categories"] or return
      cats = data["categories"] || []
      default = site.config["default_lang"]
      lang = site.config["active_lang"] || default

      papers = site.pages.select { |p| p.data["parent"] == PARENT && (p.data["lang"] || default) == lang }
      by_id = papers.map { |p| [p.data["page_id"], p] }.to_h

      seen = {}
      cats.each do |c|
        (c["papers"] || []).each do |e|
          id = e["id"]
          raise "paper_categories.yml: #{id} is in #{seen[id]} and #{c['id']}" if seen[id]
          raise "paper_categories.yml: no #{lang} page with page_id #{id}" unless by_id[id]
          seen[id] = c["id"]
        end
      end
      missing = by_id.keys - seen.keys
      raise "paper_categories.yml: no category for #{missing.join(', ')}" unless missing.empty?

      cats.each do |c|
        members = (c["papers"] || []).map { |e| by_id[e["id"]] }
        members.sort_by! { |p| [-OzPaperCategories.time(p.data["date"]).to_f, p.data["title"].to_s] }
        members.each_with_index do |p, rank|
          p.data["oz_category"] = c["id"]
          p.data["oz_rank"] = rank + 1
        end
      end
    end
  end
end
