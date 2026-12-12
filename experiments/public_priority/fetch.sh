#!/usr/bin/env bash
set -euo pipefail
src="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "${1:?Specify a local data directory}"
cd "$1"
get_file() {
  if [[ ! -f "$2" ]]; then
    curl -fsSL --retry 2 "$1" -o "$2.part" || return $?
    mv "$2.part" "$2"
  fi
}
get_file https://snap.stanford.edu/data/web-Google.txt.gz google.gz
if [[ ${2:-} == --web ]]; then
  for name in BerkStan Stanford NotreDame; do
    get_file "https://snap.stanford.edu/data/web-$name.txt.gz" "web-$name.txt.gz"
  done
  sha256sum -c "$src/WEB_SHA256SUMS"
else
  get_file https://data.vision.ee.ethz.ch/cvl/DIV2K/DIV2K_valid_HR.zip div2k.zip
  movie_url=https://files.grouplens.org/datasets/movielens/ml-20m.zip
  if ! get_file "$movie_url" ml-20m.zip; then
    # Older Linux CA stores may lack the issuer. Verify the chain with the Mozilla CA bundle.
    get_file https://repository.emsign.com/certs/EEEMIncommonOVG2C.crt intermediate.crt
    get_file https://repository.emsign.com/certs/EMIncommonOVG2C.p7c emsign.p7c
    get_file https://curl.se/ca/cacert.pem cacert.pem
    openssl x509 -in intermediate.crt -out intermediate.pem
    openssl pkcs7 -inform der -in emsign.p7c -print_certs -out chain.pem
    openssl verify -CAfile cacert.pem -untrusted chain.pem intermediate.pem
    cat cacert.pem intermediate.pem chain.pem > bundle.pem
    curl --cacert bundle.pem -fsSL --retry 2 "$movie_url" -o ml-20m.zip.part
    mv ml-20m.zip.part ml-20m.zip
  fi
fi
get_file https://codeload.github.com/NVIDIA/cuEmbed/tar.gz/792db47311f4556bda205da2e9c7a00df5bbcf5b cuembed.tar.gz
base=https://raw.githubusercontent.com/NVIDIA/cuda-samples/0ec046d5e99d7214cc8e9fbac2cc1e66f3019878
for name in convolutionSeparable.cu convolutionSeparable_common.h; do
  get_file "$base/cpp/2_Concepts_and_Techniques/convolutionSeparable/$name" "$name"
done
for name in helper_cuda.h helper_string.h; do
  get_file "$base/Common/$name" "$name"
done
if [[ ${2:-} == --web ]]; then
  grep -Ev '  (google.gz|ml-20m.zip|div2k.zip)$' "$src/SHA256SUMS" | sha256sum -c -
else
  sha256sum -c "$src/SHA256SUMS"
fi
tar -xzf cuembed.tar.gz --strip-components=1 --wildcards '*/cuembed/include/*'
