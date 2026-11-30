# shellcheck shell=bash
# checkout_roboto_origin <path>...: checks out the paths of roboto_origin, at
# the revision that Czesio pins, in .cache/roboto_origin. The checkout keeps
# the paths of earlier calls.
roboto_origin_revision=d94afba45ef029c5f77a268751ee638cc64c84d0
roboto_origin="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/.cache/roboto_origin"

checkout_roboto_origin() {
    if [ ! -d "${roboto_origin}/.git" ]; then
        git clone -q --filter=blob:none --no-checkout --sparse \
            https://github.com/Roboparty/roboto_origin.git "${roboto_origin}"
    fi
    git -C "${roboto_origin}" sparse-checkout add "$@"
    git -C "${roboto_origin}" cat-file -e "${roboto_origin_revision}^{commit}" 2>/dev/null \
        || git -C "${roboto_origin}" fetch -q origin "${roboto_origin_revision}"
    git -C "${roboto_origin}" checkout -q -f --detach "${roboto_origin_revision}"
}
