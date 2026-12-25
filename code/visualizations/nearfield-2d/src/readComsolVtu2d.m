function mesh = readComsolVtu2d(vtuPath)
%readComsolVtu2d Parse an ASCII COMSOL 2D unstructured VTU slice (x = const, yz plane).
%   mesh = readComsolVtu2d(vtuPath) returns a struct with:
%     - x, y, z      : Nx1 point coordinates (in file units, nm)
%     - tris         : Mx3 1-based triangle connectivity indices
%     - pointData    : containers.Map or struct of named PointData vectors
%     - fieldNames   : string array of original PointData array names

    arguments
        vtuPath (1,1) string
    end

    if ~isfile(vtuPath)
        error("readComsolVtu2d:FileNotFound", "VTU file not found: %s", vtuPath);
    end

    doc = xmlread(vtuPath);
    pieceList = doc.getElementsByTagName("Piece");
    if pieceList.getLength() == 0
        error("readComsolVtu2d:InvalidVtu", "No <Piece> element found in %s", vtuPath);
    end
    piece = pieceList.item(0);
    nPts  = str2double(char(piece.getAttribute("NumberOfPoints")));
    nCell = str2double(char(piece.getAttribute("NumberOfCells")));

    % Parse Point coordinates
    pointsNode = piece.getElementsByTagName("Points").item(0);
    ptsArrNode = pointsNode.getElementsByTagName("DataArray").item(0);
    ptsRaw = sscanf(char(ptsArrNode.getTextContent()), "%f");
    pts = reshape(ptsRaw, 3, nPts)';
    mesh.x = pts(:, 1);
    mesh.y = pts(:, 2);
    mesh.z = pts(:, 3);

    % Parse Cell connectivity (assume triangular cells, VTK type 5)
    cellsNode = piece.getElementsByTagName("Cells").item(0);
    cellArrays = cellsNode.getElementsByTagName("DataArray");
    conn = [];
    for k = 0:cellArrays.getLength()-1
        da = cellArrays.item(k);
        if strcmp(char(da.getAttribute("Name")), "connectivity")
            conn = sscanf(char(da.getTextContent()), "%d");
            break;
        end
    end
    if numel(conn) ~= 3 * nCell
        error("readComsolVtu2d:UnsupportedCells", ...
            "Expected %d triangle indices, found %d.", 3 * nCell, numel(conn));
    end
    mesh.tris = reshape(conn, 3, nCell)' + 1;

    % Parse PointData arrays
    pdNode = piece.getElementsByTagName("PointData").item(0);
    pdArrays = pdNode.getElementsByTagName("DataArray");
    nArrays = pdArrays.getLength();
    fieldNames = strings(nArrays, 1);
    values = cell(nArrays, 1);
    for k = 0:nArrays-1
        da = pdArrays.item(k);
        fieldNames(k + 1) = string(char(da.getAttribute("Name")));
        vals = sscanf(char(da.getTextContent()), "%f");
        if numel(vals) ~= nPts
            error("readComsolVtu2d:LengthMismatch", ...
                "Array %s has %d values, expected %d.", fieldNames(k+1), numel(vals), nPts);
        end
        values{k + 1} = vals;
    end
    mesh.fieldNames = fieldNames;
    mesh.values = values;
    mesh.getField = @(name) values{find(fieldNames == string(name), 1)};
end
