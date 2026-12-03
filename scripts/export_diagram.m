% export_diagram.m - re-export the Simulink block diagram with larger, cleaner fonts
mdl = 'healing_model';
outDir = fullfile(fileparts(fileparts(mfilename('fullpath'))), 'output');
load_system(fullfile(outDir, [mdl '.slx']));
blks = find_system(mdl, 'SearchDepth', 1, 'Type', 'Block');
for i = 1:numel(blks)
    try, set_param(blks{i}, 'FontName', 'Segoe UI', 'FontSize', 14); catch, end
end
lines = find_system(mdl, 'FindAll', 'on', 'SearchDepth', 1, 'Type', 'Line');
for i = 1:numel(lines)
    try, set_param(lines(i), 'FontName', 'Segoe UI', 'FontSize', 12); catch, end
end
set_param(mdl, 'ZoomFactor', 'FitSystem');
print(['-s' mdl], '-dpng', '-r220', fullfile(outDir, 'simulink_block_diagram.png'));
close_system(mdl, 0);
disp('DIAGRAM_OK');
