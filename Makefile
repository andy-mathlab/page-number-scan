TOOLS = stampnum readnum splitnum mimic fakebook

all: $(TOOLS)

# 실행 파일 이름은 영어로 둔다. 이름에 한글이 있으면 맥의 글자 읽기가 오류를 낸다
%: %.swift
	swiftc -O $< -o $@

test: all
	python3 -B -m unittest

.PHONY: all test
