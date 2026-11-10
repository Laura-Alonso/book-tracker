import json
import unittest

import places
import store

WORLD = json.loads(places.WORLD_FILE.read_text(encoding="utf-8"))
CONTINENTS = {"Africa", "Asia", "Europe", "North America", "Oceania", "South America"}


class WorldFile(unittest.TestCase):
    def test_every_name_points_to_a_drawn_country(self):
        codes = {feature["id"] for feature in WORLD["features"]}
        self.assertEqual(set(WORLD["aliases"].values()) - codes, set())

    def test_every_country_has_a_shape_and_continent(self):
        for feature in WORLD["features"]:
            self.assertTrue(feature["d"].startswith("M"), feature["id"])
            self.assertIn(feature["continent"], CONTINENTS, feature["id"])

    def test_small_countries_still_have_a_continent(self):
        self.assertLessEqual(set(WORLD["off_map"].values()), CONTINENTS)

    def test_names_are_stored_in_their_matching_form(self):
        for key in list(WORLD["aliases"]) + list(WORLD["off_map"]):
            self.assertEqual(places.name_key(key), key)


class Continents(unittest.TestCase):
    def test_english_spanish_and_wikidata_names(self):
        for name, continent in (
            ("Spain", "Europe"), ("España", "Europe"), ("  united   states ", "North America"),
            ("People's Republic of China", "Asia"), ("Colombia", "South America"),
            ("Nigeria", "Africa"), ("Australia", "Oceania"), ("Singapore", "Asia"),
        ):
            self.assertEqual(places.continent_of(name), continent, name)

    def test_unknown_names_have_none(self):
        for name in ("Atlantis", "", "   ", None):
            self.assertIsNone(places.continent_of(name), name)


class ContinentDimension(unittest.TestCase):
    def setUp(self):
        self.conn = store.connect(":memory:")
        store.init_db(self.conn)
        for title, country, rating in (("A", "Spain", 4), ("B", "España", 2), ("C", "France", 3),
                                       ("D", "Japan", 5), ("E", "Atlantis", 1), ("F", None, 1)):
            store.create_book(self.conn, {"title": title, "country": country, "rating": rating})

    def values(self, dimension, metric):
        result = store.stats(self.conn, dimension, metric, {})
        return {row["label"]: row["value"] for row in result["rows"]}, result

    def test_books_by_continent(self):
        values, result = self.values("continent", "books")
        self.assertEqual(values, {"Europe": 3, "Asia": 1})
        self.assertEqual(result["kind"], "map")
        self.assertEqual(result["excluded"], 2)

    def test_averages_are_per_book_not_per_country(self):
        values, _ = self.values("continent", "avg_rating")
        self.assertEqual(values["Europe"], 3.0)

    def test_country_is_drawn_as_a_map_with_rows_largest_first(self):
        result = store.stats(self.conn, "country", "books", {})
        self.assertEqual(result["kind"], "map")
        self.assertEqual([row["value"] for row in result["rows"]], [1, 1, 1, 1, 1])


if __name__ == "__main__":
    unittest.main()
