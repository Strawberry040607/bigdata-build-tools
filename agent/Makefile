.PHONY: build build-linux clean

BINARY_NAME=cluster-agent
OUTPUT_DIR=../backend/static

# Build for current platform (development)
build:
	go build -o $(BINARY_NAME) .

# Cross-compile for Linux amd64 (production target)
build-linux:
	@mkdir -p $(OUTPUT_DIR)
	GOOS=linux GOARCH=amd64 go build -ldflags="-s -w" -o $(OUTPUT_DIR)/$(BINARY_NAME) .
	@echo "Built: $(OUTPUT_DIR)/$(BINARY_NAME)"
	@ls -lh $(OUTPUT_DIR)/$(BINARY_NAME)

# Cross-compile for Linux arm64
build-linux-arm:
	@mkdir -p $(OUTPUT_DIR)
	GOOS=linux GOARCH=arm64 go build -ldflags="-s -w" -o $(OUTPUT_DIR)/$(BINARY_NAME)-arm64 .
	@echo "Built: $(OUTPUT_DIR)/$(BINARY_NAME)-arm64"

# Build all platforms
build-all: build-linux build-linux-arm

# Clean build artifacts
clean:
	rm -f $(BINARY_NAME)
	rm -f $(OUTPUT_DIR)/$(BINARY_NAME)
	rm -f $(OUTPUT_DIR)/$(BINARY_NAME)-arm64

# Download dependencies
deps:
	go mod tidy
	go mod download
