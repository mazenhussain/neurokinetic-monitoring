folder = fileparts(mfilename('fullpath'));
source = fullfile(folder,'..','..','..','data','private','Watch 1 - Dec 2 1940 receiver export.csv');
data = readtable(source);
t = data.time_s; x = data.gyro_x_deg_s;
dt = diff(t); gaps = find(dt > 0.05);
assert(numel(t)==2453 && all(dt>0) && numel(gaps)==2);
fprintf('%d samples, %.6f s, gaps %.2f and %.2f ms\n',numel(t),t(end),1000*dt(gaps));

f = figure('Visible','off','Position',[100 100 680 265]);
for k = flipud(gaps(:))'
    t = [t(1:k); NaN; t(k+1:end)];
    x = [x(1:k); NaN; x(k+1:end)];
end
plot(t,x);
grid on
xlim([0 25])
ylim([-650 650])
xlabel('Elapsed time (s)')
ylabel('X-axis angular velocity (°/s)')
xline(data.time_s(gaps) + dt(gaps)/2,'k--');
exportgraphics(f,fullfile(folder,'watch_trace.png'),'Resolution',300);
close(f);
