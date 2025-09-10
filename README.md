# Swift Dynamic Obfuscator (cfg_obf)

Swift 프로젝트의 함수 호출을 **동적 디스패치 기반 난독화**로 변환하는 도구입니다.  
이 툴체인은 3단계로 구성됩니다:

1. **`generate_exceptions.py`**  
   - Swift 소스코드를 스캔하여 "안전하지 않은" 함수들을 탐지하고 예외 목록(JSON)을 생성합니다.  
   - 보수적(whitelist) 방식으로 동작하여 안정성을 우선합니다.  

2. **`run_pipeline.py`**  
   - 예외 JSON을 자동 생성한 뒤 `last.py`를 실행하는 파이프라인 스크립트입니다.  
   - `last.py`의 주요 옵션을 직접 받아 전달할 수 있습니다.  

3. **`last.py`**  
   - 본격적인 난독화 도구.  
   - 예외 목록을 제외한 안전한 함수들을 대상으로 wrapper 삽입, per-file runtime 등록, route-key 기반 호출로 변환합니다.  
   - UI 관련 파일은 기본적으로 제외되며, `--no-skip-ui` 옵션으로 포함할 수 있습니다.  

---

## 설치

```bash
git clone https://github.com/yourname/cfg_obf.git
cd cfg_obf/dyn
chmod +x *.py