set -x
cd /c/Users/ahans/tibial-plate-f382/scripts
python patch_fea_v6.py || exit 1
timeout 900 python -u sw_health.py 2>&1 | grep -v "^watchdog" | tail -1
rm -f ../output/fea_build_log.txt ../output/mesh_convergence.csv ../output/fea_results.csv ../output/hole_stress.csv ../output/fea_*.bmp ../output/fea_*.png
echo "=== FEA v6 ==="
timeout 3000 python -u swrun.py "C:\Users\ahans\tibial-plate-f382\output\fea_macro.swb" fea_macro1 main "C:\Users\ahans\tibial-plate-f382\output\fea_build_log.txt" 2900 2>&1 | grep -v "^   eq\[" | grep -v "^DIALOG" | grep -E "FAIL|ERROR|reaction sum|convergence run|per-hole|global max|mid-span|bending stiffness|max von Mises|FOS|twist|finished|RunMacro2"
python post_fea.py 2>&1 | tail -4
cat ../output/hole_stress.csv
echo "=== renders ==="
timeout 600 python -u render_images.py all 2>&1 | tail -12
echo "=== swp generation + execution test ==="
python make_swp.py ../output/fea_macro.swb ../output/fea_macro.swp fea_macro1
python make_swp.py ../output/assembly_macro.swb ../output/assembly_macro.swp assembly_macro1
python make_swp.py ../output/plate_macro.swb ../output/plate_macro.swp plate_macro1
timeout 300 python -u sw_health.py 2>&1 | grep -v "^watchdog" | tail -1
rm -f ../output/assembly_build_log.txt
timeout 600 python -u swrun.py "C:\Users\ahans\tibial-plate-f382\output\assembly_macro.swp" assembly_macro1 main "C:\Users\ahans\tibial-plate-f382\output\assembly_build_log.txt" 500 2>&1 | grep -E "FAIL|ERROR|failed checks|RunMacro2|mates added|DIALOG"
echo "=== report ==="
python build_report.py 2>&1 | tail -3
