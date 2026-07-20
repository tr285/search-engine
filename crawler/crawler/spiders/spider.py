import scrapy


class SearchSpider(scrapy.Spider):

    name = "search"

    start_urls = [
        "https://example.com"
    ]

    def parse(self, response):

        yield {

            "url": response.url,

            "title": response.css("title::text").get(),

            "content": response.text,

        }

        for href in response.css("a::attr(href)").getall():

            yield response.follow(href, self.parse)