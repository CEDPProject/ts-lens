# -*- coding: utf-8 -*-
"""English text for messages the server writes in Korean.

The message source stays in one language. When the screen is in English the
response hook in app.py rewrites `error` and `warnings` through this table.
A message with no match keeps its original text.
"""
from __future__ import annotations

import re

_HANGUL = re.compile(r"[가-힣]")


def _odd_columns(m: re.Match) -> str:
    more = f" and {m[3]} more" if m[3] else ""
    return f"Some files have different columns: {m[1]}{more}. The other {m[4]} have [{m[5]}]."


_TABLE = [
    # CSV 읽기 오류
    (r"글자 파일이 아닙니다\(이진 파일로 보입니다\)\. CSV 로 저장해서 올리세요\.", "This is not a text file (it looks binary). Save it as CSV and upload again."),
    (r"'(.+?)' 로 읽지 못했습니다\. 인코딩을 다시 고르세요\.", r"Could not read the file as '\1'. Choose another encoding."),
    (r"글자 인코딩을 알아내지 못했습니다\. 업로드 화면에서 직접 고르세요\.", "Could not detect the text encoding. Choose one on the upload screen."),
    (r"빈 파일입니다\.", "The file is empty."),
    (r"표를 읽지 못했습니다: ", "Could not read the table: "),
    (r"내용이 없는 표입니다\.", "The table has no content."),
    (r"공백을 제거한 뒤 열 이름이 중복됩니다\. 열 이름을 구분해 주세요\.", "Column names are duplicated after trimming spaces. Make them distinct."),
    (r"시간대가 섞인 시각은 지원하지 않습니다\. 같은 시간대로 변환해 주세요\.", "Mixed time zones are not supported. Convert the times to one time zone."),
    (r"'(.+?)' 의 (\d+%) 를 시각으로 읽지 못했습니다\. 다른 열을 고르거나 형식을 확인하세요\.", r"\2 of '\1' could not be read as time. Choose another column or check the format."),
    (r"숫자 인덱스에 무한대 값을 사용할 수 없습니다\.", "A numeric index cannot contain infinite values."),
    (r"'(.+?)' 에 쓸 수 있는 숫자가 없습니다\.", r"'\1' has no usable numbers."),
    (r"'(.+?)' 에 음수가 있어 순서를 보장할 수 없습니다\. 다른 열을 인덱스로 고르거나, config/app\.yaml 의 csv\.time\.negative_index 를 offset 으로 바꾸세요\.", r"'\1' has negative values, so the order cannot be guaranteed. Choose another index column, or set csv.time.negative_index to offset in config/app.yaml."),
    (r"같은 시각이 여러 번 나옵니다 — (\d+)개 시각, (\d+)행\.", r"Some timestamps repeat: \1 timestamps, \2 rows."),
    (r" 중복 처리 방식을 고르고 다시 올리세요\.", " Choose how to handle duplicates and upload again."),
    (r" 거의 모든 시각이 똑같이 (\d+)번씩 나옵니다 — 같은 기간을 가진 파일 \d+개\(지역·지점이 다른 파일\)를 합치기 모드로 올린 경우입니다\. 이런 파일은 '개별' 모드로 올려 소스를 나누세요\. 정책으로 합치면 지역 정보가 사라집니다\.", r" Almost every timestamp appears exactly \1 times, which means \1 files covering the same period (different sites) were uploaded in merge mode. Upload them in separate mode to keep the sources apart. Merging by policy loses the site information."),
    (r"시각을 밀어서 나누려면 날짜 인덱스와 일정한 샘플링 간격이 필요합니다\. 다른 중복 처리 방식을 고르세요\.", "Shifting timestamps needs a date index and a regular sampling interval. Choose another way to handle duplicates."),
    (r"나눌 간격이 너무 좁습니다\. 다른 중복 처리 방식을 고르세요\.", "The interval is too small to split. Choose another way to handle duplicates."),
    (r"시각을 밀었는데도 중복이 남았습니다\. 다른 방식을 고르세요\.", "Duplicates remain after shifting. Choose another way."),
    (r"모르는 중복 처리 방식입니다: '(.+?)'", r"Unknown duplicate policy: '\1'"),
    (r"시각 열 '(.+?)' 이 파일에 없습니다\.", r"Time column '\1' is not in the file."),
    (r"고른 열이 파일에 없습니다: ", "Selected columns are not in the file: "),
    (r"정리하고 나니 저장할 행이 남지 않았습니다\.", "No rows remain to store after cleaning."),
    # CSV 읽기 경고
    (r"천단위 쉼표를 숫자로 되살린 열: ", "Thousands separators removed in columns: "),
    (r"쉼표를 소수점으로 읽은 열: (.+) \(config/app\.yaml 의 csv\.decimal_comma\)", r"Commas read as decimal points in columns: \1 (csv.decimal_comma in config/app.yaml)"),
    (r"열 이름이 겹쳐 번호를 붙였습니다: ", "Duplicate column names were numbered: "),
    (r"열이 하나뿐이라 행 번호를 인덱스로 붙였습니다\(row_index\)\.", "The file has one column, so row numbers were added as the index (row_index)."),
    (r"줄 끝 구분자로 생긴 빈 열 (\d+)개를 버렸습니다\.", r"Dropped \1 empty columns caused by trailing delimiters."),
    (r"이름 없는 열 (\d+)개를 그대로 두었습니다\.", r"Kept \1 unnamed columns."),
    (r"시각을 읽지 못한 (\d+)행을 제외했습니다\.", r"Excluded \1 rows with unreadable time."),
    (r"시간대 정보를 떼고 현지 시각으로 저장했습니다\.", "Time zone information was removed and local times were stored."),
    (r"날짜 자리 해석이 모호해 일-월 순으로 읽었습니다 \(config/app\.yaml 의 csv\.time\.dayfirst\)\.", "Ambiguous dates were read as day-month (csv.time.dayfirst in config/app.yaml)."),
    (r"날짜 자리 해석이 모호해 월-일 순으로 읽었습니다 \(config/app\.yaml 의 csv\.time\.dayfirst\)\.", "Ambiguous dates were read as month-day (csv.time.dayfirst in config/app.yaml)."),
    (r"숫자로 읽지 못한 (\d+)행을 제외했습니다\.", r"Excluded \1 rows that could not be read as numbers."),
    (r"음수 인덱스가 있어 전체를 \+(\S+) 옮겨 저장했습니다 \(원래 값 = 표시값 - \S+\)\.", r"The index has negative values, so all values were shifted by +\1 (original = shown - \1)."),
    (r"문자 인덱스는 사전순으로 정렬됩니다 — 시간순과 다를 수 있습니다\.", "A text index sorts alphabetically, which may differ from time order."),
    (r"중복 (\d+)행을 버렸습니다\((\w+) 값 유지\)\.", r"Dropped \1 duplicate rows (kept \2)."),
    (r"중복 (\d+)행을 평균으로 합쳤습니다\.", r"Averaged \1 duplicate rows."),
    (r"간격이 1초 미만이라 시각 형식에 소수점 이하를 더했습니다\.", "The interval is under one second, so fractions were added to the time format."),
    (r"중복 (\d+)행을 (.+?) 씩 밀어 모두 남겼습니다\.", r"Kept \1 duplicate rows by shifting each by \2."),
    (r"'(.+?)' 의 숫자 아닌 (\d+)칸을 결측으로 두었습니다\.", r"Treated \2 non-numeric cells in '\1' as missing."),
    (r"값이 하나도 없는 (\d+)행을 제외했습니다\.", r"Excluded \1 rows with no values."),
    # 업로드
    (r"행이 (\d+)개보다 적습니다 \(읽은 행: (\d+)\)", r"Fewer than \1 rows (rows read: \2)"),
    (r"열 구성이 다른 파일이 있습니다: (.+?)( 외 (\d+)개)?\. 나머지 (\d+)개는 \[(.*?)\] 입니다\.", _odd_columns),
    (r"시각 열 '(.+?)' 을 파일에서 찾지 못했습니다", r"Time column '\1' was not found in the file"),
    (r"가져올 숫자 열이 없습니다", "There are no numeric columns to import"),
    (r"같은 파일 이름이 중복됩니다\. 이름을 구분해 주세요\.", "File names are duplicated. Make them distinct."),
    (r"소스 이름이 중복됩니다\. 확장자를 제외한 파일 이름을 구분해 주세요\.", "Source names are duplicated. Make the file names distinct, ignoring extensions."),
    (r"값 열은 시각 열과 분리하고 중복 없이 선택하세요\.", "Choose value columns without duplicates and apart from the time column."),
    (r"데이터셋 '(.+?)' 가 이미 있습니다\. 덮어쓰기를 선택하세요\.", r"Dataset '\1' already exists. Choose replace."),
    (r"데이터셋 키와 파일 이름에는 경로나 제어문자를 사용할 수 없습니다\.", "Dataset keys and file names cannot contain paths or control characters."),
    # 외부 LLM
    (r"모델 이름과 API 키가 있어야 시험할 수 있습니다", "A model name and an API key are needed for the test"),
    (r"외부 LLM 메타 추정이 꺼져 있습니다 \(데이터 관리 → 모델 연결\)", "External LLM metadata inference is off (Data Management > Models)"),
    (r"미리보기 세션을 찾을 수 없습니다\. 파일을 다시 올려 주세요", "The preview session was not found. Upload the file again"),
    (r"외부 LLM 호출 실패: ", "External LLM call failed: "),
    (r"모델 응답을 JSON 으로 읽지 못했습니다", "The model response could not be read as JSON"),
    (r"provider 는 (.+) 중 하나여야 합니다", r"provider must be one of \1"),
    (r"경고·한도 금액은 숫자여야 합니다", "Warning and limit amounts must be numbers"),
    (r"경고·한도 금액은 0 이상이어야 합니다", "Warning and limit amounts must be 0 or more"),
    (r"모델 이름을 적어 주세요", "Enter a model name"),
    (r"API 키를 적어 주세요", "Enter an API key"),
    (r"OpenAI 호환 서버는 http 또는 https 주소가 필요합니다", "An OpenAI-compatible server needs an http or https address"),
    # 모델·로그인·전처리
    (r"현재 실행 모드에서 사용할 수 없는 모델입니다\. 모델 선택을 확인하세요\.", "This model is not available in the current run mode. Check the model selection."),
    (r"CPU 기본 모드는 상승·하강·봉우리·골·평탄 등 명확한 형태만 지원합니다\. 복합 문장은 모델을 연결하거나 스케치로 입력하세요\.", "CPU basic mode supports only clear shapes such as rise, decline, peak, dip and flat. For complex sentences, connect a model or use a sketch."),
    (r"로그인이 필요합니다", "Login required"),
    (r"아이디 또는 비밀번호가 맞지 않습니다", "Incorrect username or password"),
    (r"관리자만 할 수 있는 작업입니다", "Administrators only"),
    (r"MOMENT 모듈\(momentfm\)이 설치되어 있지 않습니다\. 다른 보간 방법을 고르세요\.", "The MOMENT module (momentfm) is not installed. Choose another interpolation method."),
    # 업로드 입력 검사
    (r"파일이 너무 큽니다\. 한 번에 (\d+)MB 까지 올릴 수 있습니다 \(config/app\.yaml 의 csv\.max_upload_mb\)\.", r"The file is too large. You can upload up to \1 MB at a time (csv.max_upload_mb in config/app.yaml)."),
    (r"파일마다 인코딩이 달랐습니다: ", "Files use different encodings: "),
    (r"파일마다 구분자가 달랐습니다: (\d+)종", r"Files use \1 different delimiters."),
    (r"col_meta는 JSON 객체여야 합니다\.", "col_meta must be a JSON object."),
    (r"metadata와 labels는 JSON 객체여야 합니다\.", "metadata and labels must be JSON objects."),
    (r"columns는 열 이름 배열이어야 합니다\.", "columns must be an array of column names."),
    # 모델 연결
    (r"이번 달 외부 LLM 추정 비용 (\$[\d.]+) 가 한도 (\$[\d.]+) 에 닿았습니다 — 모델 연결 탭에서 한도를 올리거나 다음 달까지 기다리세요", r"This month's estimated external LLM cost \1 has reached the limit \2. Raise the limit in the model connection tab or wait until next month."),
    (r"(vLLM|Ollama|VerbalTS) base_url 이 설정되지 않았습니다 \(config/model/text_ts\.yaml\)", r"\1 base_url is not set (config/model/text_ts.yaml)."),
    (r"(vLLM|HuggingFace) model_id가 설정되지 않았습니다", r"\1 model_id is not set."),
    (r"보안 제한으로 torch<2\.6 환경에서 non-safetensors 모델 로딩이 차단되었습니다\. ?", "Loading non-safetensors models is blocked on torch<2.6 for security. "),
    (r"safetensors 제공 모델을 사용하거나 torch>=2\.6으로 업그레이드하세요\.?", "Use a model with safetensors or upgrade to torch>=2.6."),
    (r"현재 ChatTS 가중치 포맷\(\.bin\)은 torch<2\.6 환경 보안 제한에 걸립니다\. ?", "The ChatTS weight format (.bin) is blocked on torch<2.6 for security. "),
    (r"torch>=2\.6 업그레이드 또는 safetensors 제공 모델 사용이 필요합니다\.?", "Upgrade to torch>=2.6 or use a model with safetensors."),
    (r"모델 로드 실패: ", "Failed to load the model: "),
    (r"ChatTS 서버 응답에 text 가 없습니다: ", "The ChatTS server response has no text: "),
    (r"Ollama API 호출 실패: ", "Ollama API call failed: "),
    (r"vLLM API 호출 실패 \((.+?)\): ", r"vLLM API call failed (\1): "),
    (r"Anthropic 인증 실패 — API 키를 확인하세요", "Anthropic authentication failed. Check the API key."),
    (r"Anthropic 모델을 찾을 수 없음: ", "Anthropic model not found: "),
    (r"Anthropic 요청 한도 초과 — 잠시 뒤 다시 시도", "Anthropic rate limit reached. Try again shortly."),
    (r"Anthropic API 오류 (\S+): ", r"Anthropic API error \1: "),
    (r"Anthropic 서버에 연결할 수 없음: ", "Cannot reach the Anthropic server: "),
    (r"모델이 요청을 거절했습니다\(안전 분류기\)", "The model refused the request (safety classifier)."),
    (r"출력 토큰 한도\((\d+)\)에 걸려 답이 잘렸습니다", r"The answer was cut off by the output token limit (\1)."),
    (r"지원하지 않는 외부 제공자: ", "Unsupported external provider: "),
    (r"지원하지 않는 provider: ", "Unsupported provider: "),
    (r"LLM 응답 파싱 실패: ", "Could not parse the LLM response: "),
    (r"유효하지 않은 패턴 배열: 길이 ", "Invalid pattern array: length "),
    (r"'(.+?)' 설정이 없습니다 \(config/model/text_ts\.yaml · providers\.(.+?)\)", r"Setting '\1' is missing (config/model/text_ts.yaml, providers.\2)."),
    (r"AI 끄기 모드에서는 추가 가중치를 로드하지 않습니다\.", "AI-off mode does not load additional weights."),
    (r"VerbalTS 설정 '(.+?)' 이 없습니다 \(config/model/text_ts\.yaml · providers\.verbalts\)", r"VerbalTS setting '\1' is missing (config/model/text_ts.yaml, providers.verbalts)."),
    (r"VerbalTS 서버에 연결할 수 없습니다\. tools/models/serve_verbalts\.py 실행 상태를 확인하세요\.", "Cannot reach the VerbalTS server. Check that tools/models/serve_verbalts.py is running."),
]
_TABLE = [(re.compile(pattern), repl) for pattern, repl in _TABLE]


def to_english(text):
    """Rewrite known Korean messages. Anything else comes back unchanged."""
    if not isinstance(text, str) or not _HANGUL.search(text):
        return text
    for pattern, repl in _TABLE:
        text = pattern.sub(repl, text)
    return text


def localize_payload(value):
    """Translate `error` and `warnings` anywhere in a JSON response."""
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key == "error":
                out[key] = to_english(item)
            elif key == "warnings" and isinstance(item, list):
                out[key] = [to_english(x) for x in item]
            elif isinstance(item, (dict, list)):
                out[key] = localize_payload(item)
            else:
                out[key] = item
        return out
    if isinstance(value, list):
        return [localize_payload(x) if isinstance(x, (dict, list)) else x for x in value]
    return value
