#!/bin/bash
# Strands 및 의존 패키지를 miniconda에서 복사해 Lambda 배포용 zip 생성
set -e

SITE="/Users/jeongwon_park/miniconda3/lib/python3.13/site-packages"
PKG_DIR="package"

echo "패키지 디렉토리 초기화..."
rm -rf "${PKG_DIR}"
mkdir "${PKG_DIR}"

echo "Strands 및 의존 패키지 복사 중..."

PACKAGES=(
  strands
  pydantic
  pydantic_core
  pydantic_settings
  annotated_types
  opentelemetry
  docstring_parser
  mcp
  anyio
  httpx
  httpcore
  httpx_sse
  sniffio
  h11
  starlette
  uvicorn
  referencing
  jsonschema
  jsonschema_specifications
  rpds
  typing_extensions
  typing_inspection
  click
  python_multipart
  sse_starlette
  wrapt
  deprecated
  importlib_metadata
  zipp
)

for pkg in "${PACKAGES[@]}"; do
  SRC="${SITE}/${pkg}"
  if [ -d "${SRC}" ]; then
    cp -r "${SRC}" "${PKG_DIR}/"
    echo "  ✅ ${pkg}"
  else
    echo "  ⚠️  ${pkg} (없음 - 스킵)"
  fi
done

# 핸들러 파일 복사
cp handler.py db_utils.py agent.py "${PKG_DIR}/"

echo ""
echo "패키지 크기: $(du -sh ${PKG_DIR} | cut -f1)"

echo "zip 패키징 중..."
cd "${PKG_DIR}"
zip -r ../function_strands.zip . -q
cd ..

echo "zip 크기: $(du -sh function_strands.zip | cut -f1)"
echo "DONE"
