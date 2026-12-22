#!/usr/bin/env bash
# queue_gw.sh  - build the green-wall packs two at a time (no --keep-work: saves ~1.5 GB per pack). S02/S03 reuse their overlay.
run() {
  P="$1"; AV="/home/user/shorts/clone/$P/avatar_gw/${P}_avatar_gw.mp4"
  if [ "$P" = "S05" ] || [ "$P" = "S10" ]; then AV="/home/user/shorts/clone/$P/avatar_gw/${P}_avatar_gw_graded.mp4"; fi
  SK=""; if [ "$P" = "S02" ] || [ "$P" = "S03" ]; then SK="--skip-overlay"; fi
  cd /home/user/shorts/gen && mkdir -p work/$P/out_gw
  ./build_gen.sh $P --avatar "$AV" --out /home/user/shorts/gen/work/$P/out_gw $SK --jobs 4 --workers 2 -- --pre-comp > work/$P/build_gw.log 2>&1
  echo "$P exit=$? $(date +%H:%M:%S)"
}
export -f run
printf "S02\nS03\nS08\nS09\nS12\nS14\nS07\nS05\nS10\n" | xargs -P2 -I{} bash -c 'run {}'
echo ALL_DONE
