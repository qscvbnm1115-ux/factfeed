f=zhwiki_content-20261227-$1.json.bz2
[ -f out-$1.done ] && exit
curl -sS --retry 3 "https://dumps.wikimedia.org/other/cirrus_search_index/20261227/index_name%3Dzhwiki_content/$f" | bzip2 -dc | python3 sift.py > out-$1.jsonl && touch out-$1.done; echo "$1 $(wc -l < out-$1.jsonl)" >> sift.log
