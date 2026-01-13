/**
 * Transformer 3D Preview - Three.js
 * Basit geometrik onizleme
 */

class Transformer3DViewer {
    constructor(containerId, params = {}) {
        this.container = document.getElementById(containerId);
        if (!this.container) {
            console.error('Container not found:', containerId);
            return;
        }

        // Varsayilan parametreler
        this.params = {
            core_a: params.core_a || 100,
            core_b: params.core_b || 100,
            core_height: params.core_height || 300,
            core_width: params.core_width || 150,
            lv_inner_d: params.lv_inner_d || 120,
            lv_outer_d: params.lv_outer_d || 160,
            lv_height: params.lv_height || 280,
            hv_inner_d: params.hv_inner_d || 170,
            hv_outer_d: params.hv_outer_d || 220,
            hv_height: params.hv_height || 280
        };

        this.scene = null;
        this.camera = null;
        this.renderer = null;
        this.controls = null;
        this.meshes = [];

        this.init();
        this.createModel();
        this.animate();
    }

    init() {
        const width = this.container.clientWidth;
        const height = this.container.clientHeight || 500;

        // Scene
        this.scene = new THREE.Scene();
        this.scene.background = new THREE.Color(0x1a1a2e);

        // Camera
        this.camera = new THREE.PerspectiveCamera(45, width / height, 1, 10000);
        this.camera.position.set(800, 600, 800);
        this.camera.lookAt(0, 200, 0);

        // Renderer
        this.renderer = new THREE.WebGLRenderer({ antialias: true });
        this.renderer.setSize(width, height);
        this.renderer.setPixelRatio(window.devicePixelRatio);
        this.container.appendChild(this.renderer.domElement);

        // Lights
        const ambientLight = new THREE.AmbientLight(0x404040, 0.5);
        this.scene.add(ambientLight);

        const directionalLight = new THREE.DirectionalLight(0xffffff, 0.8);
        directionalLight.position.set(500, 500, 500);
        this.scene.add(directionalLight);

        const directionalLight2 = new THREE.DirectionalLight(0xffffff, 0.4);
        directionalLight2.position.set(-500, 300, -500);
        this.scene.add(directionalLight2);

        // OrbitControls
        if (typeof THREE.OrbitControls !== 'undefined') {
            this.controls = new THREE.OrbitControls(this.camera, this.renderer.domElement);
            this.controls.enableDamping = true;
            this.controls.dampingFactor = 0.05;
            this.controls.target.set(0, 200, 0);
        }

        // Grid helper
        const gridHelper = new THREE.GridHelper(1000, 20, 0x444444, 0x333333);
        this.scene.add(gridHelper);

        // Axes helper
        const axesHelper = new THREE.AxesHelper(200);
        this.scene.add(axesHelper);

        // Resize handler
        window.addEventListener('resize', () => this.onWindowResize());
    }

    createModel() {
        // Onceki modeli temizle
        this.meshes.forEach(mesh => this.scene.remove(mesh));
        this.meshes = [];

        const p = this.params;

        // Malzemeler
        const coreMaterial = new THREE.MeshPhongMaterial({
            color: 0x666666,
            shininess: 30
        });

        const lvMaterial = new THREE.MeshPhongMaterial({
            color: 0xcc7722,  // Bakir/turuncu
            shininess: 50
        });

        const hvMaterial = new THREE.MeshPhongMaterial({
            color: 0xcc3333,  // Kirmizi
            shininess: 50
        });

        // Nuve boyutlari
        const totalWidth = 4 * p.core_a + 2 * p.core_width;
        const totalHeight = p.core_height + 2 * p.core_a;

        // Nuve - Alt boyunduruk
        const bottomYoke = new THREE.BoxGeometry(totalWidth, p.core_a, p.core_b);
        const bottomYokeMesh = new THREE.Mesh(bottomYoke, coreMaterial);
        bottomYokeMesh.position.set(0, p.core_a / 2, 0);
        this.scene.add(bottomYokeMesh);
        this.meshes.push(bottomYokeMesh);

        // Nuve - Ust boyunduruk
        const topYoke = new THREE.BoxGeometry(totalWidth, p.core_a, p.core_b);
        const topYokeMesh = new THREE.Mesh(topYoke, coreMaterial);
        topYokeMesh.position.set(0, p.core_a + p.core_height + p.core_a / 2, 0);
        this.scene.add(topYokeMesh);
        this.meshes.push(topYokeMesh);

        // Nuve - 3 bacak
        const legPositions = [
            -(p.core_a + p.core_width),  // Sol bacak
            0,                            // Orta bacak
            (p.core_a + p.core_width)     // Sag bacak
        ];

        legPositions.forEach(xPos => {
            const leg = new THREE.BoxGeometry(p.core_a, p.core_height, p.core_b);
            const legMesh = new THREE.Mesh(leg, coreMaterial);
            legMesh.position.set(xPos, p.core_a + p.core_height / 2, 0);
            this.scene.add(legMesh);
            this.meshes.push(legMesh);
        });

        // Sargilar - 3 faz
        legPositions.forEach(xPos => {
            // AG sargi (LV) - ic silindir
            const lvOuter = p.lv_outer_d / 2;
            const lvInner = p.lv_inner_d / 2;
            const lvGeom = this.createHollowCylinder(lvInner, lvOuter, p.lv_height, 32);
            const lvMesh = new THREE.Mesh(lvGeom, lvMaterial);
            lvMesh.position.set(xPos, p.core_a + (p.core_height - p.lv_height) / 2 + p.lv_height / 2, 0);
            this.scene.add(lvMesh);
            this.meshes.push(lvMesh);

            // YG sargi (HV) - dis silindir
            const hvOuter = p.hv_outer_d / 2;
            const hvInner = p.hv_inner_d / 2;
            const hvGeom = this.createHollowCylinder(hvInner, hvOuter, p.hv_height, 32);
            const hvMesh = new THREE.Mesh(hvGeom, hvMaterial);
            hvMesh.position.set(xPos, p.core_a + (p.core_height - p.hv_height) / 2 + p.hv_height / 2, 0);
            this.scene.add(hvMesh);
            this.meshes.push(hvMesh);
        });
    }

    createHollowCylinder(innerRadius, outerRadius, height, segments = 32) {
        // Ic ve dis silindir kullanarak hollow cylinder olustur
        const shape = new THREE.Shape();

        // Dis daire
        shape.absarc(0, 0, outerRadius, 0, Math.PI * 2, false);

        // Ic daire (delik)
        const hole = new THREE.Path();
        hole.absarc(0, 0, innerRadius, 0, Math.PI * 2, true);
        shape.holes.push(hole);

        // Extrude settings
        const extrudeSettings = {
            depth: height,
            bevelEnabled: false,
            steps: 1
        };

        const geometry = new THREE.ExtrudeGeometry(shape, extrudeSettings);
        // Y ekseni boyunca dondur
        geometry.rotateX(-Math.PI / 2);

        return geometry;
    }

    updateParams(newParams) {
        Object.assign(this.params, newParams);
        this.createModel();
    }

    onWindowResize() {
        const width = this.container.clientWidth;
        const height = this.container.clientHeight || 500;

        this.camera.aspect = width / height;
        this.camera.updateProjectionMatrix();
        this.renderer.setSize(width, height);
    }

    animate() {
        requestAnimationFrame(() => this.animate());

        if (this.controls) {
            this.controls.update();
        }

        this.renderer.render(this.scene, this.camera);
    }

    dispose() {
        // Temizlik
        this.meshes.forEach(mesh => {
            mesh.geometry.dispose();
            mesh.material.dispose();
            this.scene.remove(mesh);
        });

        this.renderer.dispose();
        this.container.removeChild(this.renderer.domElement);
    }
}

// Modal icin yardimci fonksiyon
function openTransformer3DModal(params, containerId = 'transformer3dContainer') {
    // Modal acildiginda viewer olustur
    const container = document.getElementById(containerId);
    if (!container) {
        console.error('3D container not found');
        return null;
    }

    // Container'i temizle
    container.innerHTML = '';

    // Viewer olustur
    return new Transformer3DViewer(containerId, params);
}
