import ebooklib
from ebooklib import epub

def main():
    book = epub.read_epub("testdata/The_Serving_of_Servants.epub")

    htmls = book.get_items_of_type(ebooklib.ITEM_DOCUMENT)
    
    for item in htmls:
        print('==================================')
        print('NAME : ', item.get_name())
        print('----------------------------------')
        print(item.get_content())
        print('==================================')


if __name__ == "__main__":
    main()
