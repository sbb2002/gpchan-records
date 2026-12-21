# gpchan-records

## Windows 로컬 GPU로 시작하기

NVIDIA GPU에서 음악을 생성하고 현재 PC의 브라우저에서 작업한다. Python 3.11 이상, Git, uv, NVIDIA 드라이버가 필요하다. FFmpeg도 PATH에 설치한다. 아래는 PowerShell 기준이다.

```powershell
git clone https://github.com/sbb2002/gpchan-records.git
Set-Location gpchan-records
python -m pip install -r requirements.txt
$env:GPCHAN_BACKEND = "local"
python studio.py setup
python webstudio.py --open
```

setup은 ACE-Step을 별도 폴더에 설치하고 PyTorch CUDA 연산을 검사한다. 첫 곡을 만들 때 추가 모델을 다운로드한다. SSH나 PEM 없이 GPU 연결 확인을 누르면 이 PC의 GPU를 조회한다. 설치 후에는 Studio.cmd로 다시 열 수 있다. GPU가 없는 환경에서는 아래의 preview와 단위 테스트를 사용할 수 있다.

- 기본값 auto는 프로젝트에 .portfw가 없으면 로컬, 있으면 대여 GPU를 사용한다. GPCHAN_BACKEND 환경 변수로 local 또는 rental을 명시할 수 있다. 설정 변경 후 웹 서버를 다시 시작한다.
- RTX 4070 Ti처럼 VRAM 13GiB 이하 환경에서는 음악 생성 모델과 5Hz 모델에 CPU 오프로딩을 요청한다. 첫 테스트는 짧은 가사로 보컬 강조 한 버전을 권장한다. 메모리가 부족하면 텍스트 기반으로 전환한다. 로컬 실기에서 검증되지 않았다.
- 로컬 실행 ID는 gpu-, 대여 실행 ID는 a10-으로 시작한다. 작업 기록은 runs, 감상용 사본은 songs에 남는다. 이들 폴더와 drafts는 Git에서 제외된다. 에이전트가 쓴 가사는 개인 drafts에 따로 보관한다.
- python -m unittest -q 로 GPU 없이 테스트한다. 선택적인 오디오 검사는 inspect_take.py에 NumPy, check_voice.py에 ACE-Step 실행 환경과 FFmpeg가 필요하다.

## 에이전트용 헤드리스 CLI

[작사 규격과 실행 안내](docs/songwriting.md) · [예시 악보](examples/song.yaml)

터미널에서 에이전트가 직접 쓴 가사로 음원까지 생성한다. 웹 서버는 실행할 필요가 없다. validate와 preview는 로컬 전용이다. generate는 아래의 GPU 선택 설정을 따른다.

```sh
python records.py validate examples/song.yaml
python records.py preview examples/song.yaml
python records.py generate examples/song.yaml --render vocal
```

## 로컬 웹 스튜디오

Windows에서 Studio.cmd를 열거나 Python 3.11 이상으로 python webstudio.py --open 을 실행한다. 주소는 http://127.0.0.1:8766 이다. 로컬 서버를 실행한 터미널은 생성과 회수가 끝날 때까지 유지한다. GPU 대여와 종료는 별도다.

- 반자동은 주제, 완전자동은 Qwen이 만든 AI 화자의 주제, 수동은 입력한 가사 원문을 사용한다. 수동은 최대 64줄과 2400자다. 섹션 표기나 빈 줄로 구간을 구분한다. 편곡 JSON이 유효하지 않으면 단어와 구간 위치로 분위기를 정한다. 실제 가창은 모델이 일부 가사를 생략하거나 반복할 수 있다.
- 보컬 강조는 5Hz 모델을 사용한다. 가이드의 코드 진행은 코드 가이드 적용 버전에만 직접 오디오로 들어간다. 가이드 탭은 실제 음원의 채보가 아니다.
- 프리셋은 이 브라우저에 입력문까지 저장한다. 보관함은 runs 아래의 검증 목록을 읽는다. 웹 작업 완료 후에는 songs에도 감상용 사본이 저장된다. 생성 중 브라우저만 닫아도 작업은 계속된다.
- 새 곡은 GPU 연결 확인 후 노래 생성으로 시작한다. 같은 컨테이너의 기존 ACE-Step 실행 환경은 재사용한다. 이전 실행 폴더를 임의로 옮기면 연결이 끊길 수 있다. 오류가 나면 runs/실행ID 아래 로그와 verified.json을 확인하고 같은 컨테이너에서 python rental.py --resume 실행ID 로 이어서 실행할 수 있다.


한 문장에서 한국어 보컬 데모 두 개를 만드는 실험. Python 3.11 권장.

## 폐기형 대여 GPU에서 실행하고 로컬로 회수하기

Windows PowerShell에서 프로젝트 루트로 이동한다. Python 3.11 이상과 Windows OpenSSH가 필요하다. .portfw에는 한 줄의 ssh -i 파일명.pem -p 포트 사용자@호스트 형식을 쓴다. 이 명령은 직접 SSH 접속용이다. .env는 사용하지 않는다.

```powershell
python rental.py --check
python rental.py
```

첫 연결에서 호스트 키를 .portfw.known_hosts에 저장한다. 호스트 키가 바뀌면 대여사에서 변경 여부를 확인한다. PEM 원본은 그대로 두고 임시 사본에 현재 실행 계정만 접근할 수 있게 한다. 원격에 보내는 소스는 rental.py의 FILES 목록에 한정한다.

설치, 작사, 46초 보컬 생성, 텍스트 생성, 가이드 기반 생성 순으로 진행한다. 각 단계가 끝날 때 원격 results의 새 파일을 로컬 runs/실행ID/results 아래로 가져온다. SHA-256 일치 후에만 대상 파일을 교체한다. 실행 로그와 소스 압축본, 검증 목록 verified.json은 runs/실행ID에 보관한다. 재다운로드 가능한 모델 가중치와 가상환경은 회수하지 않는다.

연결이 끊기면 같은 컨테이너와 키가 유효할 때 아래 명령으로 남은 결과를 회수한다. 실제 실행 ID는 시작 시 출력되며 로컬 runs 하위 폴더 이름과 같다.

```powershell
python rental.py --fetch 실행ID
```

회수 전용 명령은 미완성 작업을 재시작하지 않는다. 정상 실행 완료 시 All three WAV files verified locally 문구와 results/song 아래 세 버전의 음원, 가사, MIDI, 설정 파일을 확인한다. 원격 컨테이너와 과금은 자동으로 종료되지 않는다.

## 로컬에서 가이드 듣기

```sh
python -m unittest -v
python studio.py demo runs/first
```

demo.json은 직접 작성한 샘플이다. runs/first 아래 song.json은 가사와 의도, plan.json은 마디별 코드와 시작 시각, guide.mid와 guide.wav는 비교용 반주다. 기존 출력 폴더는 덮어쓰지 않는다.

## A10 · Ubuntu 24.04 컨테이너

대여 호스트에서 NVIDIA GPU와 드라이버를 컨테이너에 연결하고 SSH 또는 제공사 콘솔을 활성화한다. 컨테이너 안에서 호스트 드라이버를 설치하지 않는다. 첫 설정은 root 또는 sudo가 필요하다. 아래 명령은 압축 해제한 작업 폴더에서 실행한다.

```sh
sh ubuntu.sh setup
sh ubuntu.sh demo runs/check
sh ubuntu.sh compare runs/check
sh ubuntu.sh song runs/take01 --prompt "특이점이 오고 있는 지금, 네가 느끼는 감정이나 생각을 노래해줘."
```

setup은 GPU 노출 여부를 먼저 확인하고 시스템 패키지, uv와 Python 3.11을 준비한다. uv가 없으면 프로젝트 내부 .tools에 설치한다. 이후에도 sh ubuntu.sh로 실행하면 해당 경로가 자동 적용된다. 마지막 단계에서 PyTorch로 작은 행렬 곱을 검증한다.

## 이미 도구가 설치된 GPU 머신에서 직접 실행

Linux, CUDA 사용이 가능한 NVIDIA 드라이버, git, uv, 모델 다운로드용 인터넷 및 충분한 디스크가 필요하다. 접속 정보는 제어 PC에만 둔다. 원격 작업 폴더에는 아래 파일만 복사한다.

```text
studio.py compose.py write_song.py song_input.py voices.json sing.py demo.json test_studio.py README.md ubuntu.sh
```

GPU 머신의 작업 폴더에서 순서대로 실행한다. setup은 ACE-Step의 현재 기본 브랜치를 최초 한 번 받아 커밋을 출력한다. 재실행 시 기존 체크아웃을 유지한다.

```sh
python studio.py setup
python studio.py demo runs/check
python studio.py compare runs/check
python studio.py song runs/take01 --prompt "특이점이 오고 있는 지금, 네가 느끼는 감정이나 생각을 노래해줘."
```

song은 Qwen2.5-3B-Instruct로 가사와 섹션별 분위기를 작성하고 가이드를 합성한다. 작사 프로세스 종료 후 ACE-Step 1.5 Turbo를 배치 1로 실행한다. 최초 실행 시 모델을 받는다. 모델별 라이선스는 배포 전에 확인한다.

text2music/과 cover/의 WAV를 비교한다. 전자는 텍스트만 사용하며 후자는 가이드까지 사용한다. 먼저 한국어 발음, 후렴 누락, 박자와 베이스음 일치 여부를 확인한다. 두 버전의 시드는 42다. 실패 시 기존 가이드를 살려 단일 단계만 재실행할 수 있다.

```sh
cd ACE-Step-1.5
uv run --no-sync python ../sing.py ../runs/check --mode cover --strength 0.4 --seed 43
ACESTEP_DTYPE=float32 uv run --no-sync python ../sing.py ../runs/check --mode text2music
```

A10에서는 작사와 음악 생성에 BF16을 요청한다. 각 WAV 옆 params.json에 요청 정밀도와 생성 시간, PyTorch 최대 할당량을 기록한다.

FP32는 저정밀도 연산에서 NaN이 발생할 때 시도한다. VRAM과 RAM 사용량이 늘어나므로 실제 여유량과 로딩 로그를 확인한다. 음원 파일의 무음 검사는 보컬 품질을 보장하지 않는다.

현재 4/4박자, A장조와 관계단조, 한 줄당 2마디를 사용한다. 장르 3종과 감정별 진행 5종 중에서 선택한다. 가이드의 음색은 단순 합성음이며 멜로디와 최종 악기 연주는 생성 모델이 결정한다. 코드 추종률과 가사 일치도 자동 평가는 아직 없다.

[ACE-Step 설치](https://github.com/ACE-Music/ACE-Step-1.5/blob/main/docs/en/INSTALL.md) · [추론 API](https://github.com/ACE-Music/ACE-Step-1.5/blob/main/docs/en/INFERENCE.md) · [T4 이슈](https://github.com/ACE-Music/ACE-Step-1.5/issues/704)
