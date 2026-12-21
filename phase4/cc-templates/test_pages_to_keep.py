"""Already-measured pages are kept without opening the saved file."""
import domain_run


def test_a_page_already_measured_is_kept_and_its_file_is_not_required():
    pages = [
        {'url': 'https://a.example/1', 'path': '/no/such/file'},
        {'url': 'https://a.example/2', 'path': '/no/such/file'},
    ]
    assert domain_run.pages_to_keep(pages, {'https://a.example/1'}) == ['https://a.example/1']
