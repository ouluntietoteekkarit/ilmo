from __future__ import annotations
import os
import csv
from sqlite3 import Error
from typing import Callable, Collection, Optional, Sequence, TYPE_CHECKING

if TYPE_CHECKING:
    from app.form_lib.form_controller import DataTableInfo
    from app.form_lib.models import RegistrationModel


def export_to_csv(form_name: str,
                  table_info: DataTableInfo,
                  entries: Collection[RegistrationModel],
                  include_reserve_column: bool = False,
                  extra_headers: Optional[Sequence[str]] = None,
                  extra_row_fn: Optional[Callable[[RegistrationModel], Sequence[str]]] = None) -> str:

    def export_routine(form_name: str,
                       table_info: DataTableInfo,
                       entries: Collection[RegistrationModel],
                       include_reserve_column: bool,
                       extra_headers: Sequence[str],
                       extra_row_fn: Optional[Callable[[RegistrationModel], Sequence[str]]]):
        file_path = os.path.realpath(os.getcwd() + '/csv/' + form_name + "_data.csv")
        # Export data into CSV file
        print("Exporting data into CSV")

        # TODO: Ensure that generators work as intended
        # TODO: Ensure that header and rows are generated correctly
        header = list(table_info.make_header_row())
        if extra_headers:
            header.extend(extra_headers)
        if include_reserve_column:
            header.append("Varasija")

        rows = []
        for entry in entries:
            row = list(table_info.model_to_row(entry))
            if extra_row_fn is not None:
                row.extend(extra_row_fn(entry))
            if include_reserve_column:
                reserve_pos = entry.get_reserve_position()
                row.append(str(reserve_pos) if reserve_pos is not None else "")
            rows.append(row)

        with open(file_path, "w", newline='') as csv_file:
            csv_writer = csv.writer(csv_file, delimiter=",")
            csv_writer.writerow(header)
            csv_writer.writerows(rows)

        print("Data successfully exported into {}".format(file_path))
        return file_path

    try:
        return export_routine(
            form_name,
            table_info,
            entries,
            include_reserve_column,
            list(extra_headers) if extra_headers else [],
            extra_row_fn,
        )
    except Error as e:
        print(e)

    return ""
