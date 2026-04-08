"""
腾讯文档在线表格读写服务。

读取: OpenAPI V3 — GET /openapi/spreadsheet/v3/files/{file_id}/{sheet_id}/{range}
写入: OpenAPI V2 — PUT /openapi/sheetbook/v2/{file_id}/values/{sheetId}!{range}

凭证通过环境变量管理:
  TENCENT_DOCS_CLIENT_ID
  TENCENT_DOCS_ACCESS_TOKEN
  TENCENT_DOCS_OPEN_ID
  TENCENT_DOCS_FILE_ID
  TENCENT_DOCS_SHEET_ID
"""

from __future__ import annotations

import os
import re

import requests

BASE_URL = "https://docs.qq.com"


def _col_num_to_letter(col: int) -> str:
    """数字列号转字母（1-based）: 1->A, 26->Z, 27->AA, 147->EQ"""
    result = ""
    while col > 0:
        col, remainder = divmod(col - 1, 26)
        result = chr(65 + remainder) + result
    return result


def _extract_cell_text(cell: dict | None) -> str:
    """从 V3 API 单元格响应中提取文本值"""
    if not cell:
        return ""
    cell_value = cell.get("cellValue", {})
    if not cell_value:
        return ""
    return str(cell_value.get("text", cell_value.get("number", "")))


class TencentDocsService:
    """腾讯文档在线表格读写服务"""

    def __init__(self) -> None:
        self.client_id = os.getenv("TENCENT_DOCS_CLIENT_ID", "")
        self.access_token = os.getenv("TENCENT_DOCS_ACCESS_TOKEN", "")
        self.open_id = os.getenv("TENCENT_DOCS_OPEN_ID", "")
        self.file_id = os.getenv("TENCENT_DOCS_FILE_ID", "")
        self.sheet_id = os.getenv("TENCENT_DOCS_SHEET_ID", "")

    def _headers(self) -> dict[str, str]:
        return {
            "Access-Token": self.access_token,
            "Client-Id": self.client_id,
            "Open-Id": self.open_id,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def read_range(self, cell_range: str) -> dict:
        """读取指定范围的单元格数据（V3 API）"""
        url = (
            f"{BASE_URL}/openapi/spreadsheet/v3/files/"
            f"{self.file_id}/{self.sheet_id}/{cell_range}"
        )
        resp = requests.get(url, headers=self._headers(), timeout=15)
        resp.raise_for_status()
        return resp.json()

    def write_range(self, cell_range: str, rows: list[list[str]]) -> dict:
        """写入指定范围的单元格数据（V2 API）

        cell_range: A1 表示法，如 "EQ15:EQ15"
        rows: 二维字符串数组，如 [["无异常"]]
        """
        url = (
            f"{BASE_URL}/openapi/sheetbook/v2/"
            f"{self.file_id}/values/{self.sheet_id}!{cell_range}"
        )
        resp = requests.put(url, headers=self._headers(), json={"values": rows}, timeout=15)
        resp.raise_for_status()
        return resp.json()

    def find_date_column(self, month: int, day: int) -> str | None:
        """读取第1行表头，解析日期文本，返回匹配列的字母。

        如果同一天有多列匹配（不同学期），取最后一个（最新学期）。
        """
        # G(col=7) 到 EU(col=151) 分块读取第1行
        # API 限制单次最多 200 列，一次读完即可
        result = self.read_range("G1:EU1")
        grid = result.get("gridData", {})
        rows_data = grid.get("rows", [])
        if not rows_data:
            return None

        values = rows_data[0].get("values", [])
        # values 是从 G(col=7) 开始的，索引 0 对应 col=7
        col_start = 7

        matched_col = None
        date_pattern = re.compile(r"(\d+)\.(\d+)上报")

        for idx, cell in enumerate(values):
            text = _extract_cell_text(cell)
            if not text:
                continue
            m = date_pattern.search(text)
            if m and int(m.group(1)) == month and int(m.group(2)) == day:
                matched_col = col_start + idx

        if matched_col is None:
            return None
        return _col_num_to_letter(matched_col)

    def write_safe_report(
        self, row: int, month: int, day: int, text: str = "无异常"
    ) -> bool:
        """在指定行、对应日期列写入报平安结果。

        Returns:
            True 写入成功，False 写入失败或找不到日期列
        """
        col_letter = self.find_date_column(month, day)
        if not col_letter:
            return False
        cell_ref = f"{col_letter}{row}:{col_letter}{row}"
        result = self.write_range(cell_ref, [[text]])
        return result.get("ret") == 0
