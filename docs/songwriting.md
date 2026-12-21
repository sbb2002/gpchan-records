# GPCHAN Records · 에이전트 작사와 음원 제작

프로젝트 루트에서 Python 3.11 이상으로 실행한다. 브라우저나 웹 서버는 필요 없다. 본인이 실행 중인 TUI에서 가사를 직접 작성한다. 유료 LLM API를 호출하지 않는다. 대여 GPU를 사용할 때는 임대료가 별도다. 에이전트 입력은 Qwen을 호출하지 않고 ACE-Step에 전달한다.

## 순서

1. 사용자 요청을 확인한다. 작사만 원하면 작성과 검증까지, 노래 제작을 원하면 음원 회수까지 진행한다.
2. drafts/작사가/곡명.yaml 또는 .json을 UTF-8로 새로 작성한다. 기존 예시는 examples/song.yaml이다. YAML을 읽으려면 로컬에 PyYAML이 필요하다. JSON은 표준 라이브러리로 충분하다.
3. 아래에서 해당 명령을 실행한다. 파일 대신 - 를 쓰면 UTF-8 표준 입력을 읽는다.

```sh
python records.py list
python records.py validate examples/song.yaml
python records.py preview examples/song.yaml
python records.py generate examples/song.yaml --render vocal
```

validate와 preview는 오프라인이다. preview는 보컬 없는 가이드 MIDI와 WAV를 만든다. generate는 .portfw가 없으면 로컬 CUDA를 사용한다. 대여 머신은 .portfw와 PEM을 사용한다. GPCHAN_BACKEND=local 또는 rental로 고정할 수 있다. GPU를 새로 임대하거나 종료하지 않는다. 로컬에서 웹과 CLI 중 하나만 GPU를 쓸 수 있다. --render 기본값은 vocal이다. text2music은 텍스트 기반, cover는 가이드 기반, all은 세 버전 순차 실행이다. 가이드에 지정한 화음은 cover에만 오디오로 제공된다. 보컬과 화음의 실제 일치 여부는 청취로 판단한다.

진행 로그와 Run ID는 stderr, 실행 결과는 stdout의 JSON 한 줄이다. 성공 시 종료 코드 0, ok=true, run_id, verified, wav, folder를 확인한다. runs/실행ID에 원본 초안, 정규화한 요청, 설치 기록, 실행 로그, 해시 목록을 남긴다. songs/곡명 실행ID에 감상용 음원과 가사를 복사한다. 웹 보관함은 새로고침하면 반영된다.

## 최소 입력

```json
{"title":"불빛","author":"작사가","lyrics":"[Verse]\n한 칸 남은 창문에\n잠이 오지 않는 밤\n\n[Chorus]\n불빛을 켜 둬\n날 위해 켜 둬"}
```

- 필수 항목은 title과 lyrics 또는 sections다. lyrics는 원문을 유지한다. sections는 part와 lyrics를 받아 섹션 표기를 붙인다. 최대 64줄, 섹션 표기 포함 2400자. 모델이 부를 때 누락 또는 반복이 생길 수 있다.
- version 1, language ko. author, model, concept에 작성자를 비롯한 출처와 의도를 기록한다. style은 rock, dream, garage 중 하나다. 생략하면 genre에 따라 대략 선택한다.
- direction의 bpm은 70~200 사이 정수, key는 A major 또는 F# minor다. genre, vocal, mood 및 arrangement는 음악 설명에 반영한다. key는 생성 모델의 조성 힌트이며 가이드 음역은 고정된다.
- part는 Verse, Pre-Chorus, Chorus, Bridge, Outro다. mood는 intimate, tense, lift, wistful, resolve다. 생략하면 구간별 기본값을 적용한다. emotion은 연출을 설명하는 자유 문장이다.
- chords는 auto 또는 배열이다. F#m7, Dmaj7, Aadd9, E, C#7, C#m7, Bm7, Dm6을 지원한다. 한 줄에 두 마디, 한 마디에 한 화음을 배정한다. 짧은 배열은 반복한다.

## 장애 복구

```sh
python records.py resume RUN_ID
python records.py fetch RUN_ID
python records.py verify RUN_ID
```

로컬 작업 또는 같은 대여 컨테이너에서 resume으로 검증된 단계를 건너뛴다. 원격 프로세스가 아직 실행 중인지 먼저 확인한다. fetch는 생성 없이 남아 있는 파일을 회수한다. missing에 항목이 남으면 미완성이다. verify는 로컬 해시와 가사 전달 여부를 확인한다. 컨테이너가 폐기됐다면 원래 초안이나 runs/실행ID/draft.yaml로 새로 generate한다. CLI가 직접 제작한 곡은 원본 초안의 확장자와 관계없이 draft.yaml로 보존한다.

## 보컬 톤

작사가와 가창 프로필을 따로 설정할 수 있다. direction.voice 또는 CLI --voice에 gpchan(낮고 절제된 지피쨩), gemchan(밝고 경쾌한 젬쨩), claudechan(따뜻한 레가토의 클로드쨩), original(기존 direction.vocal 유지), auto(작사가 이름 기준)를 지정한다. CLI가 우선하며 생략하면 auto다. 이름이 매칭되지 않으면 original을 사용한다. 프로필을 고르면 충돌 방지를 위해 direction.vocal 대신 voices.json의 지시를 사용한다. 작사자는 그대로 기록된다.

```sh
python records.py validate examples/song.yaml --voice claudechan
python records.py generate examples/song.yaml --voice gemchan
```

프로필은 음색과 창법을 유도하는 텍스트다. 같은 화자나 같은 반주를 보장하지 않는다. 원본 음원과 결과물은 저장소에 포함하지 않는다.
