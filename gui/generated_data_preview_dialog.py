import aqt

from ..ai.openai_requests import AiOutput
from ..gui import ui_constants

class PreviewTableDialog(aqt.qt.QDialog):
    notes_accepted = aqt.qt.pyqtSignal(list)

    def __init__(self, selected_fields, ai_output: AiOutput, parent=None) -> None:
        super().__init__(parent)

        self.setWindowTitle("Preview")
        self.resize(1200, 800)
        self.setModal(False)
        self.setSizeGripEnabled(True)

        self.selected_fields = selected_fields
        self.generated_notes: list[dict[str, str]] = ai_output.output_json["generated_notes"]
        self.column_names = []

        grid = aqt.QGridLayout(self)

        self.table = aqt.qt.QTableWidget()

        self.table.setRowCount(self._calculate_amount_of_rows())
        self.table.setColumnCount(self._calculate_amount_of_cols())

        self._set_column_names()
        self._populate_table()
        self._configure_table_view()

        self.commit_buttons_box = aqt.qt.QDialogButtonBox(
            aqt.qt.QDialogButtonBox.StandardButton.Ok
            | aqt.qt.QDialogButtonBox.StandardButton.Cancel
        )

        ok_button = self.commit_buttons_box.button(aqt.qt.QDialogButtonBox.StandardButton.Ok)
        if ok_button:
            ok_button.setText("Confirm")

        self.commit_buttons_box.rejected.connect(self.reject)
        self.commit_buttons_box.accepted.connect(self.accept)

        grid.addWidget(self.table, 0, 0, 1, 2)
        grid.addWidget(self.commit_buttons_box, 1, 1, 1, 1)

    def _calculate_amount_of_rows(self) -> int:
        """Each row represents one note that was enhanced."""
        return len(self.generated_notes)

    def _calculate_amount_of_cols(self) -> int:
        """Column 0 is Apply checkbox, other columns represent the field that was used in the enhancement."""
        return 1 + len(self.selected_fields)

    def _set_column_names(self) -> None:
        self.column_names.append("Apply")
        for field_name in self.selected_fields:
            self.column_names.append(f"Generated {field_name}")

        self.table.setHorizontalHeaderLabels(self.column_names)

    def _populate_table(self) -> None:
        for row_idx, generated_note in enumerate(self.generated_notes):
            self._set_checkbox_cell(row=row_idx, col=0)

            col_idx = 1

            for generated_value in generated_note.values():
                self._set_label_cell(row_idx, col_idx, generated_value)
                col_idx += 1

    def _set_checkbox_cell(self, row:int, col:int):
        checkbox = aqt.qt.QCheckBox()
        checkbox.setChecked(True)

        checkbox.setStyleSheet(f"""
            QCheckBox::indicator {{
                width: {ui_constants.TABLE_CHECKBOX_SIZE}px;
                height: {ui_constants.TABLE_CHECKBOX_SIZE}px;
            }}
        """)

        container = aqt.qt.QWidget()
        layout = aqt.qt.QHBoxLayout(container)
        layout.addWidget(checkbox)
        layout.setAlignment(aqt.qt.Qt.AlignmentFlag.AlignCenter)
        layout.setContentsMargins(0, 0, 0, 0)

        self.table.setCellWidget(row, col, container)

    def _set_label_cell(self, row: int, col: int, text: str) -> None:
        label = aqt.qt.QLabel(str(text))
        label.setWordWrap(True)

        self.table.setCellWidget(row, col, label)

    def _configure_table_view(self) -> None:
        self.table.setVerticalScrollMode(aqt.qt.QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.table.setHorizontalScrollMode(aqt.qt.QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.table.verticalScrollBar().setSingleStep(20)

        self.table.setShowGrid(True)
        self.table.setGridStyle(aqt.qt.Qt.PenStyle.SolidLine)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionMode(aqt.qt.QAbstractItemView.SelectionMode.NoSelection)
        self.table.setFocusPolicy(aqt.qt.Qt.FocusPolicy.NoFocus)
        self.table.setStyleSheet(f"""
            QTableWidget {{
                gridline-color: {ui_constants.GRAY_GRIDLINE_COLOR};
                font-size: {ui_constants.QTABLEWIDGET_FONT_SIZE}pt;
            }}
            QTableWidget::item {{
                padding: {ui_constants.TABLE_ITEM_PADDING}px;
                font-size: {ui_constants.QTABLEWIDGET_FONT_SIZE}pt;
            }}
            QTableWidget QLabel {{
                font-size: {ui_constants.QTABLEWIDGET_FONT_SIZE}pt;
            }}
            QHeaderView::section {{
                font-size: {ui_constants.QTABLEWIDGET_HEADER_FONT_SIZE}pt;
            }}
        """)

        self.header = self.table.horizontalHeader()
        self.v_header = self.table.verticalHeader()

        self.header.setSectionResizeMode(aqt.qt.QHeaderView.ResizeMode.Interactive)
        self.header.setDefaultSectionSize(ui_constants.TABLE_COLUMN_WIDTH)
        self.table.setColumnWidth(0, ui_constants.TABLE_CHECKBOX_COLUMN_WIDTH)

        for row in range(self.table.rowCount()):
            required_height_for_row = self._calculate_row_height(row)
            self.table.setRowHeight(
                row, min(required_height_for_row, ui_constants.TABLE_MAX_ROW_HEIGHT)
            )

        self.v_header.setSectionResizeMode(aqt.qt.QHeaderView.ResizeMode.Interactive)

    def _calculate_row_height(self, row: int) -> int:
        required_height_for_row = 0

        for col in range(1, self.table.columnCount()):
            label = self.table.cellWidget(row, col)

            if label is None:
                continue

            column_width = self.table.columnWidth(col)

            required_height_for_cell = label.heightForWidth(column_width)

            required_height_for_row = max(
                required_height_for_row,
                required_height_for_cell
            )

        # There is padding of other widgets that are hard to control, so to account for that extra space is added
        extra_safety_space = ui_constants.EXTRA_SAFETY_SPACE_PADDING
        return required_height_for_row + ui_constants.TABLE_ITEM_PADDING * 2 + extra_safety_space

    def get_accepted_notes_indexes(self) -> list[int]:
        accepted_notes_indexes = []
        for row_idx, generated_note in enumerate(self.generated_notes):
            container = self.table.cellWidget(row_idx, 0)
            checkbox = container.findChild(aqt.qt.QCheckBox) if container else None
            if checkbox and checkbox.isChecked():
                accepted_notes_indexes.append(row_idx)
        return accepted_notes_indexes

    def accept(self) -> None:
        self.notes_accepted.emit(self.get_accepted_notes_indexes())
        super().accept()