"""Các giá trị liệt kê khớp với ENUM trong `database/01_schema_mysql.sql`."""

from __future__ import annotations

from enum import Enum


class PropertyType(str, Enum):
    TITLE = "title"
    STATUS = "status"
    SELECT = "select"
    MULTI_SELECT = "multi_select"
    DATE = "date"
    PERSON = "person"
    NUMBER = "number"
    CHECKBOX = "checkbox"
    ID = "id"
    RELATION = "relation"
    ROLLUP = "rollup"
    TEXT = "text"
    URL = "url"
    CREATED_TIME = "created_time"
    LAST_EDITED_TIME = "last_edited_time"


class StatusGroup(str, Enum):
    """3 nhóm cố định của thuộc tính Status (US-01.1)."""

    TODO = "todo"
    IN_PROGRESS = "in_progress"
    COMPLETE = "complete"


class LayoutType(str, Enum):
    TABLE = "table"
    BOARD = "board"
    TIMELINE = "timeline"
    CALENDAR = "calendar"
    LIST = "list"


class PageKind(str, Enum):
    RECORD = "record"
    DASHBOARD = "dashboard"
    TEMPLATE_PAGE = "template_page"


class BlockType(str, Enum):
    PARAGRAPH = "paragraph"
    HEADING_1 = "heading_1"
    HEADING_2 = "heading_2"
    HEADING_3 = "heading_3"
    TO_DO = "to_do"
    BULLETED_LIST = "bulleted_list"
    NUMBERED_LIST = "numbered_list"
    TOGGLE = "toggle"
    CALLOUT = "callout"
    DIVIDER = "divider"
    IMAGE = "image"
    FILE = "file"
    LINKED_DATABASE = "linked_database"


class DependencyType(str, Enum):
    FINISH_TO_START = "finish_to_start"
    START_TO_START = "start_to_start"
    FINISH_TO_FINISH = "finish_to_finish"
    START_TO_FINISH = "start_to_finish"


class DependencyShiftMode(str, Enum):
    SHIFT_ONLY_OVERLAP = "shift_only_overlap"
    SHIFT_ALWAYS = "shift_always"
    DO_NOT_SHIFT = "do_not_shift"


class Frequency(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"


class TriggerType(str, Enum):
    PAGE_ADDED = "page_added"
    PROPERTY_EDITED = "property_edited"


class ActionType(str, Enum):
    EDIT_PROPERTY = "edit_property"
    ADD_PAGE_TO = "add_page_to"
    EDIT_PAGES_IN = "edit_pages_in"


class OpenMode(str, Enum):
    """3 chế độ mở chi tiết Task (US-01.2)."""

    SIDE_PEEK = "side_peek"
    CENTER_PEEK = "center_peek"
    FULL_PAGE = "full_page"
