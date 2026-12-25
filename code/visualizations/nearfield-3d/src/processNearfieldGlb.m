function outPath = processNearfieldGlb(srcPath, dstPath)
%processNearfieldGlb Re-pack a COMSOL uncompressed GLB for Windows/Office compatibility.
%   Reads an uncompressed glTF 2.0 .glb (e.g. drafts/test-streamline-line.glb),
%   centers and normalizes all mesh positions to fit inside [-0.5, 0.5]^3,
%   packs float32 COLOR_0 attributes into uint8 VEC4 (saving ~1.6 MB without
%   compression extensions), sets KHR_materials_unlit on line meshes (no normals),
%   and writes a clean uncompressed GLB via writeGlb.m.

    arguments
        srcPath (1,1) string = ""
        dstPath (1,1) string = ""
    end

    thisDir = string(fileparts(mfilename("fullpath")));
    visDir = fileparts(thisDir);
    sharedDir = fullfile(fileparts(visDir), "_shared");
    addpath(sharedDir);

    if strlength(srcPath) == 0
        srcPath = fullfile(visDir, "drafts", "test-streamline-line.glb");
    end
    if strlength(dstPath) == 0
        dstPath = fullfile(visDir, "out", "nearfield-streamlines-uncompressed.glb");
    end

    raw = readAllBytes(srcPath);
    if numel(raw) < 20 || ~isequal(raw(1:4).', uint8('glTF'))
        error("processNearfieldGlb:InvalidGlb", "Not a valid GLB file: %s", srcPath);
    end

    jLen = double(typecast(raw(13:16), "uint32"));
    jStart = 21;
    jEnd = 20 + jLen;
    gltf = jsondecode(native2unicode(raw(jStart:jEnd).', "UTF-8"));

    bStart = jEnd + 1;
    bLen = double(typecast(raw(bStart:bStart+3), "uint32"));
    binData = raw(bStart+8 : bStart+7+bLen);

    % Extract embedded PNG images
    imagesPng = {};
    if isfield(gltf, "images")
        nImg = numel(gltf.images);
        imagesPng = cell(1, nImg);
        for k = 1:nImg
            imgObj = getItem(gltf.images, k);
            bv = getItem(gltf.bufferViews, imgObj.bufferView + 1);
            off = double(bv.byteOffset);
            len = double(bv.byteLength);
            imagesPng{k} = binData(off+1 : off+len);
        end
    end

    % First pass: find global bounding box across all meshes for uniform centering/scaling
    gMin = [Inf, Inf, Inf];
    gMax = [-Inf, -Inf, -Inf];
    nMeshes = numel(gltf.meshes);
    meshData = cell(1, nMeshes);

    for k = 1:nMeshes
        mObj = getItem(gltf.meshes, k);
        prim = getItem(mObj.primitives, 1);
        pos = readAccessor(gltf, binData, prim.attributes.POSITION);
        gMin = min(gMin, min(pos, [], 1));
        gMax = max(gMax, max(pos, [], 1));

        s = struct();
        if isfield(mObj, "name")
            s.name = string(mObj.name);
        else
            s.name = sprintf("mesh_%d", k - 1);
        end
        s.position = pos;
        if isfield(prim.attributes, "NORMAL")
            s.normal = readAccessor(gltf, binData, prim.attributes.NORMAL);
        end
        if isfield(prim.attributes, "TEXCOORD_0")
            s.texcoord0 = readAccessor(gltf, binData, prim.attributes.TEXCOORD_0);
        end
        if isfield(prim.attributes, "COLOR_0")
            col = readAccessor(gltf, binData, prim.attributes.COLOR_0);
            if size(col, 2) == 3
                col = [col, ones(size(col, 1), 1, "like", col)];
            end
            if isfloat(col)
                s.color0 = uint8(round(min(max(col, 0), 1) * 255));
            else
                s.color0 = uint8(col);
            end
        end
        if isfield(prim, "indices")
            s.indices = uint32(readAccessor(gltf, binData, prim.indices));
        end
        if isfield(prim, "mode")
            s.mode = double(prim.mode);
        else
            s.mode = 4;
        end
        if isfield(prim, "material")
            s.material = double(prim.material);
        else
            s.material = 0;
        end
        s.quantize = false;
        meshData{k} = s;
    end

    ctr = 0.5 * (gMin + gMax);
    maxSpan = max(max(gMax - gMin), 1e-6);
    for k = 1:nMeshes
        meshData{k}.position = single((double(meshData{k}.position) - ctr) ./ maxSpan);
    end

    % Preserve materials; mark line-only materials unlit so Windows/Office render clean colors
    nMat = numel(gltf.materials);
    materials = cell(1, nMat);
    for k = 1:nMat
        if iscell(gltf.materials)
            m = gltf.materials{k};
        else
            m = gltf.materials(k);
        end
        materials{k} = m;
    end

    usedExts = string.empty(1, 0);
    for k = 1:nMeshes
        if meshData{k}.mode == 1 || meshData{k}.mode == 0
            mIdx = meshData{k}.material + 1;
            if ~isfield(materials{mIdx}, "extensions") || ~isfield(materials{mIdx}.extensions, "KHR_materials_unlit")
                materials{mIdx}.extensions = struct("KHR_materials_unlit", struct());
                usedExts = "KHR_materials_unlit";
            end
        end
    end

    writeGlb(dstPath, meshData, materials, imagesPng, ExtensionsUsed=usedExts);
    info = dir(dstPath);
    fprintf("Wrote %s: %.2f MB (uncompressed, %d meshes)\n", dstPath, info.bytes / (1024^2), nMeshes);
    outPath = dstPath;
end

function bytes = readAllBytes(p)
    fid = fopen(p, "rb");
    if fid < 0
        error("processNearfieldGlb:IOError", "Cannot open %s", p);
    end
    cObj = onCleanup(@() fclose(fid));
    bytes = fread(fid, Inf, "*uint8");
end

function item = getItem(arr, idx1)
    if iscell(arr)
        item = arr{idx1};
    else
        item = arr(idx1);
    end
end

function arr = readAccessor(gltf, binData, accIdx)
    acc = getItem(gltf.accessors, accIdx + 1);
    bv = getItem(gltf.bufferViews, acc.bufferView + 1);
    bvOff = 0;
    if isfield(bv, "byteOffset"), bvOff = double(bv.byteOffset); end
    accOff = 0;
    if isfield(acc, "byteOffset"), accOff = double(acc.byteOffset); end
    startByte = bvOff + accOff + 1;

    switch acc.componentType
        case 5121, dtype = "uint8";   bpe = 1;
        case 5123, dtype = "uint16";  bpe = 2;
        case 5125, dtype = "uint32";  bpe = 4;
        case 5126, dtype = "single";  bpe = 4;
        otherwise, error("Unsupported componentType %d", acc.componentType);
    end
    switch string(acc.type)
        case "SCALAR", nComp = 1;
        case "VEC2",   nComp = 2;
        case "VEC3",   nComp = 3;
        case "VEC4",   nComp = 4;
        otherwise, error("Unsupported accessor type %s", acc.type);
    end

    nElem = double(acc.count);
    totalBytes = nElem * nComp * bpe;
    rawSlice = binData(startByte : startByte + totalBytes - 1);
    vals = typecast(rawSlice, dtype);
    if nComp == 1
        arr = vals(:);
    else
        arr = reshape(vals, nComp, nElem).';
    end
end
