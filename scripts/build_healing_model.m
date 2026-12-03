% build_healing_model.m
% Builds, saves, and simulates the Simulink lumped-parameter healing model
% (plate + callus load sharing) programmatically with the add_block API.
%
% Output: <outDir>\healing_model.slx
%         <outDir>\simulink_stress_vs_time.png      stress-transfer curve
%         <outDir>\simulink_block_diagram.png       rendered block diagram
%         <outDir>\simulink_results.csv             t, k_bone, k_total, share, stress
%         <outDir>\simulink_build_log.txt
%
% Physics (lumped, parallel springs bridging the fracture):
%   delta(t)   = F / (k_plate + k_bone(t))          construct deflection [m]
%   eps(t)     = (3*T/Lw^2) * delta(t)              max fibre strain of a fixed-guided
%                                                   plate segment of length Lw, thickness T
%   sigma(t)   = E * eps(t)                         plate stress [Pa]
%   k_bone(t)  = 0.3 * 3.5e6 / (1 + exp(-0.8*(t-6)))  sigmoid callus stiffening [N/m]

outDir = fullfile(fileparts(fileparts(mfilename('fullpath'))), 'output');
mdl    = 'healing_model';
logf   = fopen(fullfile(outDir, 'simulink_build_log.txt'), 'w');
L      = @(varargin) fprintf(logf, '%s  %s\n', datestr(now, 'HH:MM:SS'), sprintf(varargin{:}));
L('build_healing_model.m start  MATLAB %s', version);

% ---------------- physical parameters ----------------
E_plate   = 114e9;        % Pa   Ti-6Al-4V
T_plate   = 4.5e-3;       % m    plate thickness
W_plate   = 14e-3;        % m    plate width
Lw        = 49.5e-3;      % m    working length: clear span between inner screw-hole edges
I_plate   = W_plate * T_plate^3 / 12;             % m^4  (1.063e-10)
k_plate_calc = 12 * E_plate * I_plate / Lw^3;     % N/m  fixed-guided beam (1.199e6)
k_plate   = 1.2e6;        % N/m  spec value (matches k_plate_calc to 0.1 %)
F_axial   = 400;          % N    partial weight bearing (~0.6 BW of 70 kg)
k_intact  = 3.5e6;        % N/m  intact-tibia reference stiffness (literature)
k_frac    = 0.3;          % -    callus reaches 30 % of intact stiffness at 12 weeks
kappa     = 3 * T_plate / Lw^2;                   % 1/m  deflection -> strain (5.51)
L('I = %.4e m^4, k_plate(12EI/Lw^3) = %.4e N/m, spec 1.2e6; kappa = %.4f 1/m', I_plate, k_plate_calc, kappa);

% ---------------- model ----------------
if bdIsLoaded(mdl), close_system(mdl, 0); end
slxPath = fullfile(outDir, [mdl '.slx']);
if exist(slxPath, 'file'), delete(slxPath); end
new_system(mdl);
load_system(mdl);

% model workspace variables so every block parameter is named, not a magic number
mws = get_param(mdl, 'ModelWorkspace');
mws.assignin('E_plate',  E_plate);
mws.assignin('T_plate',  T_plate);
mws.assignin('Lw',       Lw);
mws.assignin('k_plate',  k_plate);
mws.assignin('F_axial',  F_axial);
mws.assignin('k_intact', k_intact);
mws.assignin('k_frac',   k_frac);
mws.assignin('kappa',    kappa);

pos = @(x, y, w, h) [x, y, x + w, y + h];
add_block('simulink/Sources/Constant',  [mdl '/Axial_Load'], ...
    'Value', 'F_axial', 'Position', pos(40, 60, 90, 40));
add_block('simulink/Sources/Constant',  [mdl '/Plate_Stiffness'], ...
    'Value', 'k_plate', 'Position', pos(40, 160, 90, 40));
add_block('simulink/Sources/Clock',     [mdl '/Clock'], ...
    'Position', pos(40, 270, 30, 30));
add_block('simulink/User-Defined Functions/MATLAB Function', [mdl '/Bone_Stiffness'], ...
    'Position', pos(130, 250, 130, 60));
add_block('simulink/Math Operations/Sum', [mdl '/Total_Stiffness'], ...
    'Inputs', '++', 'IconShape', 'rectangular', 'Position', pos(330, 170, 60, 60));
add_block('simulink/Math Operations/Divide', [mdl '/Construct_Deflection'], ...
    'Inputs', '*/', 'Position', pos(450, 80, 60, 60));
add_block('simulink/Math Operations/Gain', [mdl '/Deflection_to_Strain'], ...
    'Gain', 'kappa', 'Position', pos(600, 90, 90, 40));
add_block('simulink/Math Operations/Gain', [mdl '/Plate_Stress'], ...
    'Gain', 'E_plate', 'Position', pos(760, 90, 90, 40));
add_block('simulink/Sinks/Scope', [mdl '/Stress_Scope'], ...
    'Position', pos(1140, 85, 50, 50));
add_block('simulink/Sinks/To Workspace', [mdl '/Stress_Log'], ...
    'VariableName', 'plate_stress', 'SaveFormat', 'Timeseries', 'Position', pos(1140, 160, 90, 40));
add_block('simulink/Sinks/To Workspace', [mdl '/Bone_Stiffness_Log'], ...
    'VariableName', 'bone_stiffness', 'SaveFormat', 'Timeseries', 'Position', pos(520, 290, 100, 40));
add_block('simulink/Sinks/To Workspace', [mdl '/Total_Stiffness_Log'], ...
    'VariableName', 'total_stiffness', 'SaveFormat', 'Timeseries', 'Position', pos(560, 200, 100, 40));

% MATLAB Function block body (sigmoid callus stiffening)
fcnCode = sprintf([ ...
    'function k_bone = bone_stiffness(t)\n' ...
    '%%#codegen\n' ...
    '%% Callus (healing bone) axial stiffness vs. time in weeks.\n' ...
    '%% Logistic curve: mid-point at week 6, rate 0.8/week, plateau at\n' ...
    '%% 30 %% of the intact-tibia reference stiffness (3.5e6 N/m).\n' ...
    'k_bone = 0.3 * 3.5e6 * (1 / (1 + exp(-0.8 * (t - 6))));\n' ...
    'end\n']);
chart = find(slroot, '-isa', 'Stateflow.EMChart', 'Path', [mdl '/Bone_Stiffness']);
if isempty(chart)
    error('MATLAB Function block chart object not found');
end
chart.Script = fcnCode;
L('MATLAB Function block script set (%d chars)', numel(fcnCode));

% wiring
add_line(mdl, 'Clock/1',                'Bone_Stiffness/1',      'autorouting', 'on');
add_line(mdl, 'Plate_Stiffness/1',      'Total_Stiffness/1',     'autorouting', 'on');
add_line(mdl, 'Bone_Stiffness/1',       'Total_Stiffness/2',     'autorouting', 'on');
add_line(mdl, 'Bone_Stiffness/1',       'Bone_Stiffness_Log/1',  'autorouting', 'on');
add_line(mdl, 'Axial_Load/1',           'Construct_Deflection/1','autorouting', 'on');
add_line(mdl, 'Total_Stiffness/1',      'Construct_Deflection/2','autorouting', 'on');
add_line(mdl, 'Total_Stiffness/1',      'Total_Stiffness_Log/1', 'autorouting', 'on');
add_line(mdl, 'Construct_Deflection/1', 'Deflection_to_Strain/1','autorouting', 'on');
add_line(mdl, 'Deflection_to_Strain/1', 'Plate_Stress/1',        'autorouting', 'on');
add_line(mdl, 'Plate_Stress/1',         'Stress_Scope/1',        'autorouting', 'on');
add_line(mdl, 'Plate_Stress/1',         'Stress_Log/1',          'autorouting', 'on');

% signal names (shown on the diagram)
setName = @(blk, port, nm) set_param(get_param([mdl '/' blk], 'PortHandles').Outport(port), 'Name', nm);
setName('Clock', 1, 't [weeks]');
setName('Axial_Load', 1, 'F [N]');
setName('Plate_Stiffness', 1, 'k_plate [N/m]');
setName('Bone_Stiffness', 1, 'k_bone(t) [N/m]');
setName('Total_Stiffness', 1, 'k_total [N/m]');
setName('Construct_Deflection', 1, 'delta [m]');
setName('Deflection_to_Strain', 1, 'eps [-]');
setName('Plate_Stress', 1, 'sigma_plate [Pa]');

% solver / simulation settings
set_param(mdl, 'StopTime', '12', 'Solver', 'ode45', 'SolverType', 'Variable-step', ...
    'MaxStep', '0.05', 'RelTol', '1e-6', 'SaveTime', 'on', 'SaveOutput', 'on');
set_param([mdl '/Stress_Scope'], 'NumInputPorts', '1');
set_param(mdl, 'Description', sprintf(['Tibial LCP healing model: plate and callus as parallel springs. ', ...
    'sigma_plate = E * (3T/Lw^2) * F/(k_plate + k_bone(t)). Time in weeks, 0-12.']));

save_system(mdl, slxPath);
L('saved %s', slxPath);

% ---------------- simulate ----------------
out = sim(mdl, 'StopTime', '12');
ts  = out.plate_stress;
kb  = out.bone_stiffness;
kt  = out.total_stiffness;
t   = ts.Time;  sigma = ts.Data;  kbone = kb.Data;  ktot = kt.Data;
share = k_plate ./ ktot;                       % fraction of the axial load carried by the plate
L('simulated %d samples, t = 0..%.1f weeks', numel(t), t(end));
L('sigma(0) = %.1f MPa, sigma(6) = %.1f MPa, sigma(12) = %.1f MPa', ...
    sigma(1)/1e6, interp1(t, sigma, 6)/1e6, sigma(end)/1e6);
L('plate load share: %.3f at t=0, %.3f at t=12', share(1), share(end));

% csv
M = [t, kbone, ktot, share, sigma/1e6];
fid = fopen(fullfile(outDir, 'simulink_results.csv'), 'w');
fprintf(fid, 'time_weeks,k_bone_N_per_m,k_total_N_per_m,plate_load_share,plate_stress_MPa\n');
fprintf(fid, '%.4f,%.6e,%.6e,%.6f,%.4f\n', M');
fclose(fid);

% plot stress vs time (+ load share)
fig = figure('Visible', 'off', 'Position', [100 100 900 520], 'Color', 'w');
yyaxis left
plot(t, sigma/1e6, 'LineWidth', 2.2);
ylabel('Plate stress \sigma_{plate} (MPa)');
ylim([0, max(sigma/1e6)*1.15]);
yyaxis right
plot(t, share*100, '--', 'LineWidth', 1.6);
ylabel('Load carried by plate (%)');
ylim([0 105]);
xlabel('Time after fixation (weeks)');
title('Plate stress transfer during healing (400 N axial load, Ti-6Al-4V LCP)');
grid on; box on;
legend({'Plate stress', 'Plate load share'}, 'Location', 'northeast');
set(gca, 'FontSize', 11);
print(fig, fullfile(outDir, 'simulink_stress_vs_time.png'), '-dpng', '-r150');
close(fig);
L('wrote simulink_stress_vs_time.png');

% block diagram image
try
    print(['-s' mdl], '-dpng', '-r150', fullfile(outDir, 'simulink_block_diagram.png'));
    L('wrote simulink_block_diagram.png');
catch ex
    L('block diagram print failed: %s', ex.message);
end

% block inventory (for the documentation file)
blks = find_system(mdl, 'SearchDepth', 1, 'Type', 'Block');
fid = fopen(fullfile(outDir, 'simulink_block_inventory.txt'), 'w');
for i = 1:numel(blks)
    b = blks{i};
    bt = get_param(b, 'BlockType');
    switch bt
        case 'Constant',    p = ['Value = ' get_param(b, 'Value')];
        case 'Gain',        p = ['Gain = ' get_param(b, 'Gain')];
        case 'Sum',         p = ['Inputs = ' get_param(b, 'Inputs')];
        case 'Product',     p = ['Inputs = ' get_param(b, 'Inputs')];
        case 'ToWorkspace', p = ['VariableName = ' get_param(b, 'VariableName')];
        otherwise,          p = '';
    end
    fprintf(fid, '%s | %s | %s\n', strrep(b, [mdl '/'], ''), bt, p);
end
lines = find_system(mdl, 'FindAll', 'on', 'SearchDepth', 1, 'Type', 'Line');
fprintf(fid, '--- lines ---\n');
for i = 1:numel(lines)
    src = get_param(lines(i), 'SrcBlockHandle'); dst = get_param(lines(i), 'DstBlockHandle');
    if src > 0 && all(dst > 0)
        for j = 1:numel(dst)
            fprintf(fid, '%s -> %s\n', get_param(src, 'Name'), get_param(dst(j), 'Name'));
        end
    end
end
fclose(fid);

close_system(mdl, 0);
L('done');
fclose(logf);
disp('BUILD_OK');
