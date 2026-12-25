function rootDir = findWorkspaceRoot(startDir)
%findWorkspaceRoot Locate the NanoTRAACES WP01 Design workspace root directory.
%   rootDir = findWorkspaceRoot() walks upward from this function's location
%   until a folder containing both 'Database/database.mat' and 'Deliverables'
%   is found.
%
%   rootDir = findWorkspaceRoot(startDir) begins the upward search from
%   startDir.

    arguments
        startDir (1,1) string = ""
    end

    if strlength(startDir) == 0
        startDir = string(fileparts(mfilename("fullpath")));
    end

    cur = startDir;
    for k = 1:10
        if isfile(fullfile(cur, "Database", "database.mat")) && ...
                isfolder(fullfile(cur, "Deliverables"))
            rootDir = cur;
            return;
        end
        parent = string(fileparts(cur));
        if parent == cur || strlength(parent) == 0
            break;
        end
        cur = parent;
    end

    error("findWorkspaceRoot:NotFound", ...
        "Could not locate workspace root containing Database/database.mat from '%s'.", startDir);
end
