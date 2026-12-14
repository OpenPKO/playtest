restart_scope() {
    local paths server_paths
    paths=$(cat)
    server_paths=$(grep -v '^client/' <<<"$paths" || true)
    if [ -z "$paths" ]; then
        echo all
    elif [ -z "$server_paths" ]; then
        echo none
    elif ! grep -qvx -e openpko-version -e 'web/signup/.*' <<<"$server_paths"; then
        echo signup
    else
        echo all
    fi
}
