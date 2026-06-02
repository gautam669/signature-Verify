/**
 * signature3d_plotly.js
 * Handles the 3D surface plot visualization of the drawn signature using Plotly.js.
 */

document.addEventListener('DOMContentLoaded', function() {
    const generate3DPlotBtn = document.getElementById('generate3DPlotBtn');
    
    if (generate3DPlotBtn) {
        generate3DPlotBtn.addEventListener('click', function() {
            generate3DPlot();
        });
    }

    function generate3DPlot() {
        const canvas = document.getElementById('signature-pad');
        const ctx = canvas.getContext('2d');
        const width = canvas.width;
        const height = canvas.height;
        
        // Performance optimization: Take a snapshot of the canvas data
        const imgData = ctx.getImageData(0, 0, width, height).data;

        // Plotly surface plot requires a 2D array for Z values
        // We downsample to keep performance snappy
        const skip = 4; 
        const zData = [];
        
        // We iterate through y then x to build the 2D grid
        for (let y = 0; y < height; y += skip) {
            const row = [];
            for (let x = 0; x < width; x += skip) {
                const idx = (y * width + x) * 4;
                const r = imgData[idx];
                const g = imgData[idx + 1];
                const b = imgData[idx + 2];
                const a = imgData[idx + 3];

                // Calculate intensity: 1.0 for black/ink, 0.0 for white/background
                // If it's transparent or pure white, intensity is 0
                let intensity = 0;
                if (a > 10) {
                    intensity = (255 - (r + g + b) / 3) / 255;
                }
                
                row.push(intensity);
            }
            zData.push(row);
        }

        const data = [{
            z: zData,
            type: 'surface',
            colorscale: 'Viridis',
            contours: {
                z: {
                    show: true,
                    usecolormap: true,
                    highlightcolor: "#42f4f4",
                    project: { z: true }
                }
            },
            showscale: false
        }];

        const layout = {
            title: {
                text: '3D VR Interactive Signature Visualization',
                font: { size: 16 }
            },
            autosize: true,
            margin: {
                l: 30,
                r: 30,
                b: 50,
                t: 60,
            },
            paper_bgcolor: 'rgba(0,0,0,0)',
            plot_bgcolor: 'rgba(0,0,0,0)',
            scene: {
                xaxis: { 
                    title: 'Width (X)',
                    gridcolor: '#e2e8f0',
                    zerolinecolor: '#cbd5e1'
                },
                yaxis: { 
                    title: 'Height (Y)',
                    gridcolor: '#e2e8f0',
                    zerolinecolor: '#cbd5e1'
                },
                zaxis: { 
                    title: 'Intensity (Z)',
                    range: [0, 1.2],
                    gridcolor: '#e2e8f0',
                    zerolinecolor: '#cbd5e1'
                },
                camera: {
                    eye: { x: 1.5, y: 1.5, z: 1.2 }
                }
            }
        };

        const config = {
            responsive: true,
            displayModeBar: true,
            modeBarButtonsToRemove: ['sendDataToCloud'],
            displaylogo: false
        };

        // Smoothly scroll to the graph container after generating
        const container = document.getElementById('plotly-3d-container');
        container.style.display = 'block';
        
        Plotly.newPlot('plotly-3d-div', data, layout, config);
        
        container.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
});
