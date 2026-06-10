import argparse
import urllib.parse

import requests

OZON_SEARCH_API = "https://www.ozon.ru/api/composer-api.bx/page/json/v2"

# Формирует URL запроса к внутреннему JSON-эндпойнту Ozon для поиска
# query: текст поискового запроса, page: номер страницы, limit: количество результатов

def build_search_url(query: str, page: int = 1, limit: int = 100) -> str:
    encoded_query = urllib.parse.quote(query, safe="")
    return f"{OZON_SEARCH_API}?url=/search/?text={encoded_query}&page={page}&limit={limit}"


# Сравнивает найденное значение с искомым SKU без учета регистра и пробелов
def value_matches_sku(value, sku: str) -> bool:
    if value is None:
        return False
    return str(value).strip().lower() == str(sku).strip().lower()


# Обходит вложенные словари и списки, чтобы найти SKU в любом поле товара
def recursive_contains_sku(data, sku: str) -> bool:
    if isinstance(data, dict):
        for value in data.values():
            if isinstance(value, (str, int, float)) and value_matches_sku(value, sku):
                return True
            if isinstance(value, (dict, list)) and recursive_contains_sku(value, sku):
                return True
    elif isinstance(data, list):
        for item in data:
            if recursive_contains_sku(item, sku):
                return True
    return False


# Определяет, является ли переденный объект записью товара в выдаче Ozon
def is_product_entry(item) -> bool:
    if not isinstance(item, dict):
        return False

    keys = {key.lower() for key in item.keys()}
    product_signals = {
        "offerid",
        "sku",
        "vendorcode",
        "article",
        "productcode",
        "product_id",
        "id",
    }
    metadata_signals = {"title", "name", "price", "brand", "rating", "price_value"}

    if keys & product_signals:
        return bool(keys & metadata_signals or "offerid" in keys or "sku" in keys or "vendorcode" in keys)

    return False


# Собирает все объекты товаров из ответа API, обходя вложенные структуры
def collect_product_entries(data):
    if isinstance(data, dict):
        if is_product_entry(data):
            yield data
            return
        for value in data.values():
            yield from collect_product_entries(value)
    elif isinstance(data, list):
        for item in data:
            yield from collect_product_entries(item)


# Выполняет поиск товара по SKU в первых 100 результатах выдачи Ozon
def search_ozon_sku_position(query: str, sku: str):
    url = build_search_url(query, page=1, limit=100)
    headers = {
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (compatible; Python requests)"
    }

    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError):
        return "not_found"

    products = list(collect_product_entries(data))
    for position, product in enumerate(products, start=1):
        if recursive_contains_sku(product, sku):
            return position

    return "not_found"


def main():
    parser = argparse.ArgumentParser(
        description="Ищет артикул товара в выдаче Ozon и возвращает позицию в первых 100 результатах"
    )
    parser.add_argument("query", help="Поисковый запрос Ozon")
    parser.add_argument("sku", help="Артикул товара (SKU)", default="")
    args = parser.parse_args()

    result = search_ozon_sku_position(args.query, args.sku)
    print(result)


# Точка входа: парсинг аргументов командной строки и запуск поиска
if __name__ == "__main__":

    main()
