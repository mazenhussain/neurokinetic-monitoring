function export_pdathome_labels(root)
% Python cannot read MATLAB tables or categoricals, so write them out:
%   <root>/labels_csv/<id>_<field>.csv    each label table
%   <root>/labels_csv/<id>_tremorside.txt tremor side (tremor patients only)
% Usage: export_pdathome_labels('C:\path\to\parkinson-at-home')
out = fullfile(root, 'labels_csv');
mkdir(out);
for file = ["labels_PD_phys_tremor", "labels_HC_phys"]
    S = load(fullfile(root, 'video_annotations', file + ".mat"));
    for L = S.labels(:)'
        for field = string(fieldnames(L))'
            if istable(L.(field))
                writetable(L.(field), fullfile(out, L.id + "_" + field + ".csv"));
            end
        end
        if isfield(L, 'tremorside') && ~isempty(L.tremorside)
            writelines(string(L.tremorside), fullfile(out, L.id + "_tremorside.txt"));
        end
    end
end
end
