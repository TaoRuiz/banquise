"""Tests de l'action write_doc_page (connecteur BookStack mocké)."""

from unittest.mock import MagicMock

import pytest

from ops.actions.write import write_doc_page as write_doc_page_module
from ops.actions.write.write_doc_page import write_doc_page
from tests.conftest import build_fake_client_context

BOOK = {"id": 3, "name": "Fromagerie Dupont"}


@pytest.fixture
def fake_bookstack(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Remplace le connecteur BookStack et la lecture du projet par des mocks."""
    fake_connector = MagicMock()
    fake_connector.build_client = build_fake_client_context()
    fake_connector.find_book_by_name.return_value = BOOK
    fake_connector.find_page_in_book.return_value = None
    fake_connector.create_page.return_value = {"id": 9}
    fake_connector.build_page_link.return_value = "http://bookstack/link/9"
    monkeypatch.setattr(write_doc_page_module, "bookstack", fake_connector)
    monkeypatch.setattr(write_doc_page_module, "find_project", lambda identifier: {"name": "Fromagerie Dupont"})
    return fake_connector


def test_missing_book_is_created_before_the_page(fake_bookstack: MagicMock) -> None:
    fake_bookstack.find_book_by_name.return_value = None
    fake_bookstack.create_book.return_value = BOOK

    write_doc_page("fromagerie-dupont", "Formulaire de contact", "# Doc", dry_run=False)

    fake_bookstack.create_book.assert_called_once()
    assert fake_bookstack.create_page.call_args.args[1] == 3


def test_identical_page_is_not_rewritten(fake_bookstack: MagicMock) -> None:
    fake_bookstack.find_page_in_book.return_value = {"id": 9, "markdown": "# Doc"}

    report = write_doc_page("fromagerie-dupont", "Formulaire de contact", "# Doc\n", dry_run=False)

    assert "rien à faire" in report
    fake_bookstack.update_page_markdown.assert_not_called()
    fake_bookstack.create_page.assert_not_called()


def test_changed_page_is_updated_not_duplicated(fake_bookstack: MagicMock) -> None:
    fake_bookstack.find_page_in_book.return_value = {"id": 9, "markdown": "# Ancienne doc"}

    write_doc_page("fromagerie-dupont", "Formulaire de contact", "# Doc", dry_run=False)

    fake_bookstack.update_page_markdown.assert_called_once()
    fake_bookstack.create_page.assert_not_called()


def test_dry_run_writes_nothing(fake_bookstack: MagicMock) -> None:
    fake_bookstack.find_book_by_name.return_value = None

    write_doc_page("fromagerie-dupont", "Formulaire de contact", "# Doc", dry_run=True)

    fake_bookstack.create_book.assert_not_called()
    fake_bookstack.create_page.assert_not_called()
