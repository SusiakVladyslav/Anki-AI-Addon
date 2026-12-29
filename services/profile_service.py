from aqt import mw
from aqt.operations import QueryOp
from anki.notes import Note
from aqt.browser import Browser

from typing import Any
import json

from ..gui import notifications
from ..utils import gui_utils
from ..ai.openai_requests import send_open_ai_request, AiOutput
from ..gui.generated_data_preview_dialog import PreviewTableDialog


class ProfileService:
    def __init__(self, browser, profile_settings):
        self.profile_settings: dict[str, Any] = profile_settings
        self.browser: Browser = browser

        self.prompt: str = self.profile_settings["prompt_text"]
        self.ai_model: str = self.profile_settings["selected_model"]

        self.selected_fields = self.profile_settings["selected_fields"]

        self.selected_card_type = self.profile_settings["selected_card_type"]
        self.generate_as_new_cards: bool = self.profile_settings["generate_as_new_cards"]
        self.deck_for_generated_cards: str | None = self.profile_settings["deck_for_generated_cards"]

        self.ai_decides_card_count = self.profile_settings["ai_decides_card_count"]

        self.add_tag_to_generated_cards: bool = self.profile_settings["add_tag_to_generated_cards"]
        self.tag_name_for_generated_cards: str | None = self.profile_settings["tag_name_for_generated_cards"]

    def apply_profile(self, parent, input_data, selected_notes, template: dict[str, Any]):
        input_data_json = json.dumps(input_data, indent=2)

        op = QueryOp(
            parent=parent,
            op = lambda _: send_open_ai_request(
                model=self.ai_model,
                prompt=self.prompt,
                input_data=input_data_json,
                selected_fields=self.selected_fields,
                send_card_template_to_ai = self.profile_settings["send_card_template_to_ai"],
                send_css_card_template_to_ai = self.profile_settings["send_css_card_template_to_ai"],
                template=template,
                ai_decides_card_count=self.ai_decides_card_count,
            ),

            success=lambda ai_output: self.show_preview_table(
                ai_output=ai_output,
                selected_notes=selected_notes,
                selected_fields=self.selected_fields
            )
        )

        op.with_progress("AI is generating data for enhancement...").run_in_background()

    def show_preview_table(self, ai_output: AiOutput, selected_notes, selected_fields):
        preview_table_dialog = PreviewTableDialog(parent=self.browser, ai_output=ai_output, selected_fields=selected_fields)
        preview_table_dialog.notes_accepted.connect(
            lambda accepted_notes_indexes: self._apply_results_to_notes(
                accepted_notes_indexes=accepted_notes_indexes,
                ai_output=ai_output,
                selected_notes=selected_notes
            )
        )
        preview_table_dialog.show()

        money_spent_on_input, money_spent_on_output, total_money_spent = gui_utils.calculate_spent_money(
            input_tokens= ai_output.input_tokens,
            output_tokens= ai_output.output_tokens,
            model = self.ai_model
        )

        notifications.successful_notes_generation(
            time_spent=ai_output.time_spent,
            input_tokens=ai_output.input_tokens,
            output_tokens=ai_output.output_tokens,
            money_spent_on_input=money_spent_on_input,
            money_spent_on_output=money_spent_on_output,
            total_money_spent=total_money_spent,
            ai_model=self.ai_model,
            parent=self.browser
        )

    def _apply_results_to_notes(self, accepted_notes_indexes: list[int], ai_output: AiOutput, selected_notes: list[Note]):
        generated_notes:list[dict[str, str]] = ai_output.output_json["generated_notes"]

        if self.generate_as_new_cards:
            self._create_new_notes(accepted_notes_indexes, generated_notes)
            notifications.show_successful_notes_creation(
                amount_of_notes=len(accepted_notes_indexes),
                creation_deck=self.deck_for_generated_cards,
                parent=self.browser
            )
        else:
            self._replace_existing_notes(accepted_notes_indexes, generated_notes, selected_notes)
            notifications.show_successful_notes_replacement(parent=self.browser)

        self.browser.onSearchActivated()
        if self.browser.editor.note:
            self.browser.editor.loadNote()

    def _create_new_notes(self, accepted_notes_indexes:list[int], generated_notes:list[dict[str, str]]) -> None:
        deck_id = mw.col.decks.id_for_name(self.deck_for_generated_cards)
        note_type = mw.col.models.by_name(self.selected_card_type)

        for index, generated_note in enumerate(generated_notes):
            if index in accepted_notes_indexes:
                new_note = mw.col.new_note(note_type)

                for field_name, field_data in generated_note.items():
                    new_note[field_name] = field_data

                    if self.add_tag_to_generated_cards:
                        # if tag_name contains space it will add a tag for each word instead of just 1 tag
                        new_note.add_tag(self.tag_name_for_generated_cards)

                mw.col.add_note(new_note, deck_id)

    @staticmethod
    def _replace_existing_notes(accepted_notes_indexes, generated_notes: list[dict[str, str]], selected_notes: list[Note]):
        for index, (original_note, generated_note) in enumerate(zip(selected_notes, generated_notes)):
            if index in accepted_notes_indexes:
                for field_name, field_data in generated_note.items():
                    original_note[field_name] = field_data

                original_note.col.update_note(original_note)
