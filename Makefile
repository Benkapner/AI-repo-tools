VERSION ?= $(shell git describe --tags --always --dirty 2>/dev/null || echo "dev")
LDFLAGS := -ldflags "-X main.version=$(VERSION)"

.PHONY: build clean release

build:
	go build $(LDFLAGS) -o art ./cmd/art

clean:
	rm -f art art-*

release: clean
	GOOS=darwin GOARCH=arm64 go build $(LDFLAGS) -o art-darwin-arm64 ./cmd/art
	GOOS=darwin GOARCH=amd64 go build $(LDFLAGS) -o art-darwin-amd64 ./cmd/art
	GOOS=linux GOARCH=amd64 go build $(LDFLAGS) -o art-linux-amd64 ./cmd/art
