# NULを含むデータはバイナリとして扱い、空ファイルと既存の空行は許容する。
def valid_final_newline:
  . == "" or contains("\u0000") or endswith("\n");
