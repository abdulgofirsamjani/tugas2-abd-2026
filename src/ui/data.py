"""Cache hasil kueri Phase 3 berdasarkan sumber, revisi, dan filter."""

from dataclasses import dataclass
from datetime import date

import streamlit as st

from src import news_analytics as news
from src.phase3_adapter import RawDataset


dataset_info = st.cache_data(show_spinner=False, ttl=600, max_entries=8)(news.get_dataset_info)
cache_query = st.cache_data(show_spinner=False, ttl=300, max_entries=64)
summary = cache_query(news.get_filtered_summary)
trend = cache_query(news.get_trend)
sources = cache_query(news.get_source_domains)
lengths = cache_query(news.get_length_distribution)
keywords = cache_query(news.get_keyword_counts)
articles = cache_query(news.get_articles)


@dataclass(frozen=True)
class Filters:
    search_text: str
    search_field: str
    start_date: date | None
    end_date: date | None
    include_undated: bool
    interval: str
    keyword_source: str
    page_size: int

    @property
    def query(self) -> dict:
        return {
            "search_text": self.search_text,
            "search_field": self.search_field,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "include_undated": self.include_undated,
        }

    def totals(self, dataset: RawDataset) -> dict:
        # Tanpa filter, agregat yang sama sudah tersedia di profil sumber.
        if not self.search_text and not self.start_date and not self.end_date and self.include_undated:
            return dataset_info(dataset)
        return summary(dataset, **self.query)
