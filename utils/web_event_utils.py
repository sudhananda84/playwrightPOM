"""Wraps every Playwright element interaction (click, type, select, drag, ...)
with an explicit precondition check, consistent logging, and exception
handling, so page objects never call `page.locator(...)` actions directly.

Logging is stubbed with print() for now - swap _log_info/_log_warning/
_log_error for calls into utils/logger.py once that module exists.
"""
from typing import Optional, Union

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Locator, Page
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

LocatorLike = Union[str, Locator]

DEFAULT_TIMEOUT = 10000  # ms


class WebEventUtils:
    def __init__(self, page: Page, default_timeout: int = DEFAULT_TIMEOUT):
        self.page = page
        self.default_timeout = default_timeout

    # ---------------------------------------------------------------- #
    # internal helpers
    # ---------------------------------------------------------------- #

    def _resolve(self, locator: LocatorLike) -> Locator:
        return locator if isinstance(locator, Locator) else self.page.locator(locator)

    def _log_info(self, message: str) -> None:
        print(f"[INFO] {message}")

    def _log_warning(self, message: str) -> None:
        print(f"[WARNING] {message}")

    def _log_error(self, message: str) -> None:
        print(f"[ERROR] {message}")

    def _verify_precondition(
        self, element: Locator, locator: LocatorLike, action_name: str, state: str, timeout: int
    ) -> None:
        try:
            element.wait_for(state=state, timeout=timeout)
        except PlaywrightTimeoutError as e:
            self._log_error(
                f"Precondition failed before '{action_name}': element '{locator}' "
                f"was not '{state}' within {timeout}ms. {e}"
            )
            raise

    def _perform(
        self,
        action_name: str,
        locator: LocatorLike,
        func,
        *,
        precondition_state: Optional[str] = "visible",
        timeout: Optional[int] = None,
    ):
        timeout = timeout or self.default_timeout
        element = self._resolve(locator)

        if precondition_state:
            self._verify_precondition(element, locator, action_name, precondition_state, timeout)

        try:
            result = func(element, timeout)
            self._log_info(f"'{action_name}' succeeded on element '{locator}'")
            return result
        except (PlaywrightTimeoutError, PlaywrightError) as e:
            self._log_error(f"'{action_name}' failed on element '{locator}': {e}")
            raise
        except Exception as e:
            self._log_error(f"Unexpected error during '{action_name}' on element '{locator}': {e}")
            raise

    # ---------------------------------------------------------------- #
    # mouse actions
    # ---------------------------------------------------------------- #

    def click(self, locator: LocatorLike, timeout: Optional[int] = None) -> None:
        self._perform("click", locator, lambda el, t: el.click(timeout=t), timeout=timeout)

    def double_click(self, locator: LocatorLike, timeout: Optional[int] = None) -> None:
        self._perform("double_click", locator, lambda el, t: el.dblclick(timeout=t), timeout=timeout)

    def right_click(self, locator: LocatorLike, timeout: Optional[int] = None) -> None:
        self._perform(
            "right_click", locator, lambda el, t: el.click(button="right", timeout=t), timeout=timeout
        )

    def hover(self, locator: LocatorLike, timeout: Optional[int] = None) -> None:
        self._perform("hover", locator, lambda el, t: el.hover(timeout=t), timeout=timeout)

    # ---------------------------------------------------------------- #
    # keyboard / text actions
    # ---------------------------------------------------------------- #

    def fill_text(self, locator: LocatorLike, text: str, timeout: Optional[int] = None) -> None:
        self._perform("fill_text", locator, lambda el, t: el.fill(text, timeout=t), timeout=timeout)

    def type_text_slow(
        self, locator: LocatorLike, text: str, delay: int = 50, timeout: Optional[int] = None
    ) -> None:
        """Types one character at a time via press_sequentially - use only when the
        page needs real keydown/keyup events (e.g. search-as-you-type); fill_text
        is faster and sufficient for plain form fields."""
        self._perform(
            "type_text_slow",
            locator,
            lambda el, t: el.press_sequentially(text, delay=delay, timeout=t),
            timeout=timeout,
        )

    def clear_text(self, locator: LocatorLike, timeout: Optional[int] = None) -> None:
        self._perform("clear_text", locator, lambda el, t: el.fill("", timeout=t), timeout=timeout)

    def press_key(self, locator: LocatorLike, key: str, timeout: Optional[int] = None) -> None:
        self._perform("press_key", locator, lambda el, t: el.press(key, timeout=t), timeout=timeout)

    # ---------------------------------------------------------------- #
    # selection actions
    # ---------------------------------------------------------------- #

    def select_dropdown_by_value(
        self, locator: LocatorLike, value: str, timeout: Optional[int] = None
    ) -> None:
        self._perform(
            "select_dropdown_by_value",
            locator,
            lambda el, t: el.select_option(value=value, timeout=t),
            timeout=timeout,
        )

    def select_dropdown_by_label(
        self, locator: LocatorLike, label: str, timeout: Optional[int] = None
    ) -> None:
        self._perform(
            "select_dropdown_by_label",
            locator,
            lambda el, t: el.select_option(label=label, timeout=t),
            timeout=timeout,
        )

    def select_dropdown_by_index(
        self, locator: LocatorLike, index: int, timeout: Optional[int] = None
    ) -> None:
        self._perform(
            "select_dropdown_by_index",
            locator,
            lambda el, t: el.select_option(index=index, timeout=t),
            timeout=timeout,
        )

    # ---------------------------------------------------------------- #
    # checkbox / radio actions
    # ---------------------------------------------------------------- #

    def check(self, locator: LocatorLike, timeout: Optional[int] = None) -> None:
        self._perform("check", locator, lambda el, t: el.check(timeout=t), timeout=timeout)

    def uncheck(self, locator: LocatorLike, timeout: Optional[int] = None) -> None:
        self._perform("uncheck", locator, lambda el, t: el.uncheck(timeout=t), timeout=timeout)

    # ---------------------------------------------------------------- #
    # file / drag actions
    # ---------------------------------------------------------------- #

    def upload_file(
        self, locator: LocatorLike, file_path: Union[str, list], timeout: Optional[int] = None
    ) -> None:
        self._perform(
            "upload_file",
            locator,
            lambda el, t: el.set_input_files(file_path, timeout=t),
            timeout=timeout,
        )

    def drag_and_drop(
        self, source_locator: LocatorLike, target_locator: LocatorLike, timeout: Optional[int] = None
    ) -> None:
        timeout = timeout or self.default_timeout
        source = self._resolve(source_locator)
        target = self._resolve(target_locator)

        self._verify_precondition(source, source_locator, "drag_and_drop (source)", "visible", timeout)
        self._verify_precondition(target, target_locator, "drag_and_drop (target)", "visible", timeout)

        try:
            source.drag_to(target, timeout=timeout)
            self._log_info(f"Dragged element '{source_locator}' onto '{target_locator}'")
        except (PlaywrightTimeoutError, PlaywrightError) as e:
            self._log_error(
                f"drag_and_drop failed from '{source_locator}' to '{target_locator}': {e}"
            )
            raise

    def scroll_into_view(self, locator: LocatorLike, timeout: Optional[int] = None) -> None:
        self._perform(
            "scroll_into_view",
            locator,
            lambda el, t: el.scroll_into_view_if_needed(timeout=t),
            timeout=timeout,
        )

    # ---------------------------------------------------------------- #
    # read / query helpers
    # ---------------------------------------------------------------- #

    def get_text(self, locator: LocatorLike, timeout: Optional[int] = None) -> str:
        return self._perform(
            "get_text", locator, lambda el, t: el.inner_text(timeout=t), timeout=timeout
        )

    def get_all_texts(self, locator: LocatorLike) -> list:
        """Multi-element read - skips the single-element visibility precondition."""
        return self._perform(
            "get_all_texts", locator, lambda el, t: el.all_inner_texts(), precondition_state=None
        )

    def get_attribute(
        self, locator: LocatorLike, attribute_name: str, timeout: Optional[int] = None
    ) -> Optional[str]:
        return self._perform(
            "get_attribute",
            locator,
            lambda el, t: el.get_attribute(attribute_name, timeout=t),
            timeout=timeout,
        )

    def get_input_value(self, locator: LocatorLike, timeout: Optional[int] = None) -> str:
        return self._perform(
            "get_input_value", locator, lambda el, t: el.input_value(timeout=t), timeout=timeout
        )

    # ---------------------------------------------------------------- #
    # instant state checks (no wait - these ARE the check)
    # ---------------------------------------------------------------- #

    def is_visible(self, locator: LocatorLike) -> bool:
        element = self._resolve(locator)
        try:
            result = element.is_visible()
            self._log_info(f"is_visible('{locator}') -> {result}")
            return result
        except PlaywrightError as e:
            self._log_error(f"is_visible check failed on '{locator}': {e}")
            raise

    def is_enabled(self, locator: LocatorLike) -> bool:
        element = self._resolve(locator)
        try:
            result = element.is_enabled()
            self._log_info(f"is_enabled('{locator}') -> {result}")
            return result
        except PlaywrightError as e:
            self._log_error(f"is_enabled check failed on '{locator}': {e}")
            raise

    def is_checked(self, locator: LocatorLike) -> bool:
        element = self._resolve(locator)
        try:
            result = element.is_checked()
            self._log_info(f"is_checked('{locator}') -> {result}")
            return result
        except PlaywrightError as e:
            self._log_error(f"is_checked check failed on '{locator}': {e}")
            raise